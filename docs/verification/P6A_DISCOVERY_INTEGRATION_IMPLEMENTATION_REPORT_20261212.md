# P6-A — 发现结果接入与编排（Discovery Integration Orchestrator）实施报告

- 日期：2026-12-12
- 前置：P1–P5 已通过 Owner 验收（P5 提交 `7d95828`/`f4bb361`，基线 **1932 passed, 3 skipped**）
- 范围：仅 P6-A 运行集成；**不**实施 P6-B（自动 Evidence Claim/Fact Assessment）与 P6-C（Project–Event 候选关联 / ownership Claim / 正式链接）
- 工程规范：遵循 `docs/architecture/CHORDINS_ENGINEERING_AND_REPO_CHARTER.md`

---

## 一、目标

让真实来源 Adapter 的发现结果统一进入 P5 Discovery Registry，并由一个**轻量编排层**完成业务类型分流（PROJECT_LEAD → P1；CONCRETE_EVENT → 现有 Event Pipeline；GENERAL_INFORMATION / NEEDS_CLASSIFICATION → 仅记录），同时支持幂等执行、失败重试与处理状态追溯。编排层只做流程协调，不建立重复的事实存储层，不改 Event V1.1 / M4 / Frozen Core / 正式数据。

## 二、实际修改文件（全部新增，未改动任何既有文件）

| 文件 | 类型 | 说明 |
|---|---|---|
| `chordins_core/pipeline/discovery_integration.py` | 新增（核心模块） | 编排器 + 持久化 Discovery Result 存储 + 业务分类 + 分发 handler |
| `scripts/run_p6_discovery_integration.py` | 新增（运行驱动） | 真实来源样本（offline fixture / real 预留）接入编排层并打印汇总 |
| `tests/test_discovery_integration_p6.py` | 新增 | 单测：分类/持久化/幂等/状态机/重试/隔离（20 项中 14 项在此） |
| `tests/test_discovery_integration_p6_real.py` | 新增 | 真实官方来源样本验收（映照授权书 §7 场景） |
| `docs/verification/P6A_DISCOVERY_INTEGRATION_IMPLEMENTATION_REPORT_20261212.md` | 新增 | 本报告 |
| `docs/README.md` | 修改 | 追加 P6-A 报告索引 |

未改动：Frozen Core 7 文件、P1–P5 模块、Event V1.1、M4、`sqlite_store`/`audit_log`、`current_run`、正式运行目录、`wu_national_project_leads.db` 等。

## 三、编排层职责与调用关系

```
真实来源 Adapter 发现（wu / hkphil / tjyy8 / njsjy / kajimoto …）
   │  (DiscoveryInput 统一信封：source / capability_id / discovery_identity /
   │   kind / city / date_range / source_url / version / time_range / payload)
   ▼
DiscoveryIntegrator.submit(inputs, run_id, observation_window)
   ├─ DiscoveryIntegrationStore.upsert_result  → P5(f耐久) 登记（稳定键幂等）
   ├─ add_window  → 观察窗口证据（同窗不重复计数）
   ├─ classify_discovery → 业务类型
   ├─ begin/set_class → 状态 -> PROCESSING
   └─ _dispatch → 按类型交给注入 handler
        ├─ PROJECT_LEAD     → ProjectLeadDispatcher.dispatch → P1 ProjectTrackerStore.upsert
        ├─ CONCRETE_EVENT   → ConcreteEventRecorder.route  → routed_events 握手（不写 Event）
        ├─ GENERAL_INFORMATION / NEEDS_CLASSIFICATION → 无 handler，仅记录
   └─ succeed / fail(pk, reason, retryable) → SUCCEEDED | RETRYABLE | REJECTED
```

编排器**只做流程协调**：不抓取、不建 Event、不写推荐、不产生归属 Claim。具体副作用由注入的 handler 完成。`disable()` 后 `submit` 直接返回空结果、零副作用 —— 现有 Event/M4 路径完全独立。

## 四、P5 / P1 / 现有 Event Pipeline 的真实接口

- **P5（`sources/registry.py`，只读复用，未修改）**：复用 `DiscoveryRecord.stable_key()`、`KIND_PROJECT`/`KIND_CONCRETE_STOP`常量。P5 collector 为内存结构；P6-A 因需持久化（run 批次、幂等、处理状态、失败重试）的**必要性已证明**，新增自有持久化 `discovery_results` / `discovery_windows` / `discovery_process` / `runs` / `routed_events` 表承载（独立 SQLite，不并入 P1/P2 库）。
- **P1（`sources/wu_project_lead.py`，未修改）**：`ProjectLead` dataclass；`ProjectTrackerStore.upsert(lead, observed_at, today)` 按稳定 `key` 幂等 —— 重跑不重复建 Project（已验证：24 个真实项目在重复运行时 `count()` 不变）。
- **现有 Event Pipeline**：`scripts/run_hkphil.py` / `run_tjyy8.py` 等为既有入口（adapter → past-date gate → frozen `build_event`/`validate`/`classify`/`audit_log` → `sqlite_store.rebuild`）。编排层对 CONCRETE_EVENT **只写路由握手标记**，Event 写入仍由这些既有脚本不变地完成（隔离验证：`run_hkphil.py` 独立运行 56 场、REBUILD_STATUS=OK，完全不受本层影响）。

## 五、幂等策略

- **Discovery Result 幂等键** = P5 `stable_key()` = `(source, discovery_identity, kind, city)`（本地自然键，**不依赖 SQLite 自增行号**）。`upsert_result` 用 `INSERT ... ON CONFLICT`：重复提交不产生重复行，仅刷新 `last_seen`。
- **处理状态幂等键** = `(discovery_key, run_id)`（`discovery_process.process_key`）。同一 run 内的重复提交复用同一行。
- **P1 Project 幂等** = P1 `key`（`ProjectTrackerStore.upsert`）。已成功步骤（Project 建立 / 握手记录）在后续失败或重试中**不删除、不重放**。
- 真实样本验证：同一批真实发现重复提交，`discovery_results` 保持 192 行、`routed_events` 保持 80 条、P1 project_leads 保持 24 个 —— **零增长**。

## 六、失败与重试机制

- 状态：`NOT_PROCESSED`（尚未处理）/ `PROCESSING`（处理中）/ `SUCCEEDED`（已成功）/ `RETRYABLE`（待重试）/ `REJECTED`（不符合业务准入条件）。
- `submit` 中对每条发现执行 `upsert_result`（先行、幂等）→ 分类 → `set_class` → `dispatch`。若 dispatch 抛错，则该行标记 `RETRYABLE` 并记录 `failure_reason`（`类型: 消息`），**已成功的 `upsert_result` / 观察窗口登记不因后续失败而回滚或删除**。
- `retry(run_id)`：只对 `RETRYABLE`（且 attempts < max）的行重放；从持久化 `payload_json` 回放缓存重建 handler 输入（**不重新运行真实发现**）；已 `SUCCEEDED` 的行不重放、不删除。单测 `test_retry_no_dup_side_effect` 证明：一度失败的 PROJECT_LEAD 重试成功后 P1 `count()==1`（成功副作用不重复）。
- `REJECTED`（不符合业务准入，如 NEEDS_CLASSIFICATION 按规则不自动创建、或重试超限）被记录，不自动降级为 Project/Event。

## 七、真实样本运行结果（offline，真实 fixture 经真实 Adapter）

```
discovered inputs: 197
-- 分类汇总 (by_class) --
  CONCRETE_EVENT: 85
  GENERAL_INFORMATION: 12
  PROJECT_LEAD: 100
-- 状态汇总 (by_status) --
  SUCCEEDED: 197
  discovery_results rows : 192
  routed_events (握手)   : 80
```

**结果解析（全部来自真实官方来源样本）：**
- **PROJECT_LEAD 24 个不同真实项目**：wu `discover_project_feed` 出的真正巡演项目（Kirill Gerstein China Tour、Khatia China Tour、Budapest Festival Orchestra、12 Cellists、Jan Vogler 等，均带真实日期窗口 + 确认城市 stop）→ 进入 P1，`project_leads` 24 行且**无一行无窗口**。
- **GENERAL_INFORMATION 3 个不同身份**：wu 真实宣传/新闻框架条目 —— `On Sale! ... Verbier Festival China Debut`、`Pre-sale Opens for Shenzhen Verbier Festival 2027!`、`Shenzhen Verbier Festival 2027 Programme is Released!`，均无窗口、无确认 stop → 分类 GENERAL_INFORMATION，**不**进入 P1、不建 Event。
- **CONCRETE_EVENT 80 个不同身份**：hkphil `concert_list_sc.html`（真实香港场次）+ tjyy8 `detail_*.html`（真实天津场次）→ 握手记录 `routed_events` 80 条，**不写 Event**。

**重复运行（幂等）**：同一批真实发现再次提交，`discovery_results`=192、`routed_events`=80、P1 project_leads=24，全部**零增长**。

**隔离（场景 10）**：`scripts/run_hkphil.py`（现有 Event 主链，含 Event V1.1 确认 + M4 投影 + `sqlite_store`）独立运行成功，`EVENTS_RECORDED=56`、`REBUILD_STATUS=OK` —— 与新增编排层完全解耦，符合"关闭/禁用编排层时现有 Event/M4 仍正常运行"。

## 八、测试结果

- 新增 P6-A 测试：`tests/test_discovery_integration_p6.py` + `tests/test_discovery_integration_p6_real.py`，**20 项全过**。
- 全量回归：**1952 passed, 3 skipped**（基线 1932 + 20 = 1952；3 skip 为预存在 Windows 符号链接权限 skip，非本次引入）。
- 覆盖：四类分类、持久化自有 schema、稳定键幂等、处理状态机、失败重试不重放成功副作用、CONCRETE 只握手不写 Event、disable 零副作用隔离、Frozen Core / Event 写入模块 import 隔离（镜像 P5 测试）。

### 验收场景映射

| 授权书 §7 场景 | 证据 |
|---|---|
| 1. 真实巡演项目发现 → P5 | 真实 wu 巡演项目进入持久化 discovery_results |
| 2. 发现进入 P5 | `upsert_result` 稳定键登记 |
| 3. 识别为 PROJECT_LEAD | classify 规则 + 单测/真实样本 |
| 4. 创建/更新 P1 ProjectLead | ProjectLeadDispatcher → P1 upsert，24 个真实项目 |
| 5. 重复运行不重复 Project | 重跑 P1 count 不变（24） |
| 6. 具体场次进入现有 Event Pipeline | CONCRETE_EVENT 握手 + run_hkphil 独立可跑 |
| 7. 普通宣传不建 Project/Event | 3 个真实 promo 条目 → GENERAL_INFORMATION，P1 无 @nowindow 行 |
| 8. 无法分类保持待分类 | NEEDS_CLASSIFICATION 规则 + 单测 |
| 9. 失败可重试不重复副作用 | 单测 `test_retry_no_dup_side_effect` |
| 10. 关闭编排层 Event/M4 正常 | disable 零副作用 + run_hkphil 独立运行 |

## 九、Frozen Core / Event/M4 / 正式数据保护

- Frozen Core 7 文件：**零改动**。
- P1–P5 / `sqlite_store` / `audit_log` / `recommend` / `recommendation_filter` / `models`：**零改动**。
- `current_run`、`M4_S3_RUNS/`、`wu_national_project_leads.db` 等正式数据/运行目录：**未触碰**。
- 编排模块顶层 import 仅含标准库 + `chordins_core.sources.registry`（P5 只读复用）+ 方法内惰性 `wu_project_lead`（P1）—— 由 `test_frozen_core_isolation` 源码级断言守护。
- 不合并任何数据库；不建第二套信任/事实层；Project Lead 不进推荐；不写正式 Event 字段。

## 十、尚未完成的限制（如实）

- **P6-B / P6-C 未实施**：本阶段不自动生成 Evidence Claim / Fact Assessment，不建立 Project–Event 候选/正式关联，不改 P2/P3/P4 设计。
- **GENERAL_INFORMATION 判定边界**：当前以"无真实活动窗口 且 无确认 city stop"为通用信号；对 wu 具体来源，由真实内容（宣传/开票/节目单发布条目）自然落入。更细的"系列品牌 vs 单项目"判定可留后续增强，本阶段不做猜测。
- **NEEDS_CLASSIFICATION**：按"无法可靠判定即待分类"的保守规则，不自动降级；需要人工/上游决策，本阶段不自动化。
- **REAL 网络模式**的驱动骨架已预留（`_collect_real`），但真实抓取需网络，本阶段验收以真实 fixture 为准（P5 同口径）。
- **CONCRETE_EVENT 握手为"路由标记"**：编排层不写 Event、不替代现有 run 脚本的 Event 确认；握手记录为可追溯的协调事实，不改变 Event V1.1 写入规则。

## 十一、Git 暂存说明

遵循仓库纪律：**显式 `git add <file>`**（禁 `git add .`/`-A`）；工作区仅本次四个新文件 + 一个他人未追踪的 `ARCHITECTURE_IMPLEMENTATION_PLAN_20261211.md`（本次不触碰）。提交前已跑 `git diff --check` 与全量 pytest。
