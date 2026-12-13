# M7-E 阶段报告：Anticket 正式再采集 + M4 候选输入审查

- 日期：2026-12-13
- 阶段：M7-E（执行 A：正式再采集 + 城市规范化；执行 B：M4 候选输入准备 + 差异审查）
- 性质：**本轮目标是确认新采集事实能否安全进入下一次 M4 正式交付，不直接发布**。未生成正式 M4 delivery、未切换 `current_run`、未发布。
- 前置：M7-D G1 fallback 修复（`b00db96`）、M7-D 最终口径修正（`82d2f6c`）、M7-D G2 快照完整性诊断（只读报告）。

---

## 1. 执行环境

| 项 | 值 |
|---|---|
| Git 分支 | `master` |
| 工作区状态 | 无已暂存/已修改代码变更；仅有未跟踪受保护文件 `ARCHITECTURE_IMPLEMENTATION_PLAN_20261211.md`（未触碰）与 G2 诊断报告 |
| 使用代码提交 | `b00db96`（M7-D G1 fallback）+ `82d2f6c`（口径修正），均已在本分支 HEAD |
| 采集入口 | `scripts/run_anticket.py --real`（复用 M7-D G1 空枚举受控 fallback，未改代码） |
| 采集时间 | run_started_at `2026-12-13T07:21:36+00:00`（= 北京时间 15:21），run_finished_at `07:22:06+00:00` |
| run_id | `c8123a4102a945f0957133c19d523be9` |
| 隔离方式 | 全部输出写入 gitignored 任务目录 `._m7e_anticket_recapture_20261213/`；未写正式指针 / M4 输入 / current_run / 正式数据库 |

**执行前检查要点（A1）**：
- 当前采集入口 `run_anticket.py --real` 只写 `--audit-dir`/`--out`（独立空目录），**不会**自动修改正式指针、不触发 M4 发布、不覆盖旧文件 → 可直接隔离执行。
- 旧 Anticket M4 输入位于 `M4_S3_RUNS/20261210-145414-247553/inputs/anticket-e5cde98b0c8640289a4c9ce79d211d6a.ndjson`（11-27 run，5 事件），**未覆盖、未改动**。
- 现有正式数据 / SQLite / 输出目录写入行为：仅经 `sqlite_store.rebuild` 重建到隔离的 `out.sqlite`，未触碰任何正式库。

---

## 2. 正式采集结果（A2）

- **采集记录数量**：43 条 Event（`events_emitted=43`，`outcome=ok_with_output`，`page_errors=0`）。
- **NDJSON（原始证据）**：`._m7e_anticket_recapture_20261213/audit/anticket-c8123a4102a945f0957133c19d523be9.ndjson`（45 行＝1 header + 43 event + 1 meta）。
- **G1/按日 fallback 均正常**：stderr 明确记录 42 条 G1 空枚举重检（`session enum empty, explicit startTime … returned 1125`）+ 7 条按日 fallback（`ticket interface unavailable`）；`22454/22870/22869/22794` 均在按日 fallback 组并被保留（→ past gate 决定是否写入）。
- **采集失败/异常**：无（page_errors=0，无 REAL_SKIP）。
- **city 原始**：`上海市`（37 条）、`苏州市`（6 条）。

### A3 城市规范化（按现有正式流程，未新增映射规则）
- 复用 M6 已批准流程：`event_json.city == "上海市" → "上海"`，重算 `snapshot_hash`（用冻结 `audit_log._snapshot_hash`，已断言一致）；`event_id` 不变（`make_event_id`/`normalize_city` 已规范化城市，上海市与上海指纹相同）。
- 结果：**37 条规范化成功（上海市→上海）**；**6 条 `苏州市` 按原样保留**（苏州是合法独立城市，`_CITY_CANONICAL` 未映射→不改写，无需新增规则）。
- **未识别城市**：无（全部 上海市/苏州市 均已覆盖）。
- **跨城市错误归属**：无。苏州站事件（`[苏州站]`/`苏州站` 标题）city=苏州市，与上海事件 event_id 不同（指纹含 canonical city），不冲突。
- **重复事件**：0（43 个不同 event_id）。
- 规范化产物：`._m7e_anticket_recapture_20261213/inputs/anticket-c8123a4102a945f0957133c19d523be9.ndjson`（43 event；37 行 hash 变化＝规范化行）。

### A4 G1 / G2 目标复核

| Program | 项目 | 本轮采集事件 | 判定 |
|---|---|---|---|
| 22454 | Phantom 剧院魅影(0926) | 按日 fallback 保留，但其场次 2026-09-29 属过去 → **被 past-date gate 丢弃**，不在 43 条输出 | ✅ **未错误进入推荐**（历史 NON_CLASSICAL，即使在场也不可推荐） |
| 22870 | 南迁(022627) | **2027-02-26 19:30**，`event_id=c03453a5`，city=上海，venue=上海大剧院/hall=大剧场，**scope=CLASSICAL / status=VERIFIED** / ticket=UNKNOWN | ✅ 真实未来场次，完整 Event V1.1，满足 VERIFIED+CLASSICAL，城市/日期正确，ticket 不升级 |
| 22869 | Soul Ferry 灵魂摆渡(030527) | 2027-03-05 19:30，**scope=NON_CLASSICAL / VERIFIED** / UNKNOWN | ✅ 正确 NON_CLASSICAL，不会进入推荐 |
| 22794 | Notre Dame 巴黎圣母院(020827) | 2027-02-08 19:30，**scope=None / NEEDS_CHECK** / UNKNOWN | ✅ 保持现有分类，**未自动升级**（未改分类策略） |

**22870 完整性**：Event V1.1 必备字段（event_id / event_name / event_date / start_time / city / venue）全齐；`ticket_price=¥80-480`、`venue_hall=大剧场` 可选字段也在；`ticket_status=UNKNOWN`（遵守原始证据，未擅自升级）；无重复/错误跨场次扩展（仅 1 条 Discovery 首场事实）。

---

## 3. 旧 / 新输入差异（B2）

对比基准：旧输入 `…inputs/anticket-e5cde98b…ndjson`（11-27 run，**5 事件**）vs 新候选输入 `…/inputs/anticket-c8123a41…ndjson`（**43 事件**）。

| # | 统计项 | 数值 | 说明 |
|---|---|---|---|
| 1 | 旧记录数 / 新记录数 | 5 / 43 | 新输入大幅扩增（跨快照新增可追溯） |
| 2 | 新增事件 | **39** | 均可追溯 event_id（见下） |
| 3 | 已有事件更新 | **0** | 4 条共同 event_id 在 scope/status/ticket/city/date/venue 上**零变化** |
| 4 | 消失（本轮未再采集） | **1** | `120626 叙事的焰火`（2026-12-06）——**已过期**历史场次，被过去日 gate 正确丢弃（非质量回退） |
| 5 | 已过期场次 | 新输入 0（旧输入该 1 条 120626 为过期） | past-date gate 生效 |
| 6 | 未来场次 | 新输入 **43/43** | 全部在今日之后 |
| 7 | 重复事件 | **0** | 43 个不同 event_id |
| 8 | 城市变化 | 新输入：上海 37 / 苏州市 6；旧输入全上海 | 苏州市为合法的巡演站（苏州狮山/苏州站），按原样保留；无跨城市错配 |
| 9 | 分类变化 | 共同 4 条 scope **零变化**；新增 39 条各为已验证分类 | 未改分类规则 |
| 10 | 推荐资格变化 | 共同 4 条无一变化 | `is_recommendable=VERIFIED∧CLASSICAL` 未放宽 |
| 11 | ticket 状态变化 | **零**（全部保持 UNKNOWN） | ticket 从未自动升级 |

**新增事件的代表性清单（可追溯 event_id）**：22870 南迁 `c03453a5`、22869 灵魂摆渡 `5eefbdd1`、22828 迎财神 `cfc4eebf`、22837 十二生肖 `2f16e6ad`、玫瑰之声 `36ffc554`、咏春 `8533d122`、上海歌剧院新年音乐会 `b8db336e`、克莱德曼苏州站 `d210d36a` 等（共 39 条均在同 NDJSON 内）。

**回归影响**：旧输入 3 条可推荐（120626/冬之旅/歌剧魅影）中，**冬之旅、歌剧魅影在新输入完整保留且字段不变**；仅 `120626`（12-06，已过期）消失——属**正确过期**，非丢失。**无其他来源记录被覆盖/删除/改变**（本轮仅生成独立候选 NDJSON，未触碰 M4 输入目录与其他来源）。

---

## 4. 推荐影响（B3）

以今日 `2026-12-13`、30 天窗口（→2027-01-12）为基线（严格沿用 `is_recommendable=VERIFIED∧CLASSICAL`）：

- **新增潜在推荐（推荐基础、未来场次）**：新输入内 **9 条** CLASSICAL+VERIFIED；其中 **3 条在当前窗口内**（全部为本轮新增）：咏春 12-18、上海歌剧院新年音乐会 12-31、玫瑰之声 01-09。
- **22870 南迁**：CLASSICAL+VERIFIED+完整 V1.1，但日期 2027-02-26 **超出当前 30 天窗口**（>01-12）→ **具备进入下一次 M4 输入的资格**（完全符合 event+VERIFIED+CLASSICAL+UNKNOWN），但**当下不处于窗口内**；窗口随正式运行日期前移后将成为可推荐。**判定：满足进入 M4 输入条件，不满足当前窗口 INCLUDED**。
- **被正确排除**：22454（NON_CLASSICAL+已过期）、22869（NON_CLASSICAL）、22794（None/NEEDS_CHECK）——三者均不会进入推荐。
- **无原有推荐因本次输入变化而意外消失**：仅 120626 过期消失（正确）；冬之旅、歌剧魅影保留。
- **尚待人工判断**：无（本轮为输入准备与差异审查，不进行正式推荐发布；INCLUDED/OUTSIDE_WINDOW 由正式运行窗口决定）。

---

## 5. 发布前结论（交付）

- **新 Anticket 输入完整可信**：是。源自实时真实官方后端（run `c8123a41`），G1 空枚举 fallback 修复在作用（42 条空枚举重检 + 7 条按日 fallback）、全部真实原始证据（含 1125 重检 stderr）保留在同一 NDJSON；43 条全为今日之后场次、0 重复、ticket 全 UNKNOWN、城市规范化忠实（上海市→上海，苏州市保留）、event_id 可追溯至 run_id。
- **是否适合作下一次 M4 正式运行输入**：**是**（作为候选输入）。它比 11-27 旧输入（已冻结、含 1 条已过期事件）更完整、更当前；与其他来源无覆盖/冲突。
- **是否存在需要 Owner 决策的问题**：
  1. **苏州 6 条（苏州市）是否纳入同一 Anticket M4 输入**：苏州为巡演站（苏州狮山/苏州站），与上海为不同城市。按"保留原始事实"原则已保留；是否与上海合并为一个 Anticket 输入或另分城市，属发布口径决定。
  2. **120626 / 22454 过期**：确认按过去日 gate 丢弃为正确行为。
  3. **22794 scope 维持 None/NEEDS_CHECK**：维持现有分类，不自动升级（本任务已遵守）。
  4. **窗口基线**：正式 M4 运行时 `today` 将决定 INCLUDED 集；22870（02-26）当前在窗外，窗口前移后可推荐。
- **是否建议进入下一阶段正式 M4 交付**：**建议进入**（在 Owner 确认上述决策后）。新输入完整性、可追溯性、无回归均满足；切换 `current_run` + 生成正式 delivery 属正式发布，需另行授权，本轮未执行。

---

## 6. 交付物路径

| 项 | 路径 |
|---|---|
| 原始采集证据 NDJSON | `._m7e_anticket_recapture_20261213/audit/anticket-c8123a4102a945f0957133c19d523be9.ndjson`（43 event，run `c8123a41`） |
| **新 M4 候选输入（城市规范化）** | `._m7e_anticket_recapture_20261213/inputs/anticket-c8123a4102a945f0957133c19d523be9.ndjson`（43 event；上海 37 + 苏州市 6） |
| 采集 stdout/stderr | `._m7e_anticket_recapture_20261213/stdout.log` / `stderr.log` |
| 重建 SQLite（隔离，仅佐证） | `._m7e_anticket_recapture_20261213/out.sqlite` |
| 旧 Anticket M4 输入（未改动） | `M4_S3_RUNS/20261210-145414-247553/inputs/anticket-e5cde98b0c8640289a4c9ce79d211d6a.ndjson`（5 event，11-27 run） |

> 注：`._m7e_anticket_recapture_20261213/` 被 `/._*` gitignore 覆盖，**不入库**（与以往 `.m?_*` 隔离证据一致）。

---

## 7. 边界与合规确认

- **未运行正式 M4 发布**、未生成新正式 delivery、**未修改 `current_run`**（指针仍为 `20261210-145414-247553`）。
- **未覆盖 11-27 旧 Anticket 输入**、未覆盖历史正式交付。
- **未修改** Frozen Core / Event V1.1 / M4 推荐规则 / `is_recommendable=VERIFIED∧CLASSICAL`。
- **未修改 22794 分类策略**（保持 None/NEEDS_CHECK）。
- **未新增** 调度器 / daemon / cron / 自动化基础设施。
- **未将临时输出写入正式推荐结果**（候选输入在 gitignored 任务目录）。
- **未提交、未推送 Git**；未清理既有数据库/历史快照/临时证据。
- 本报告为`docs/verification/`文档，**不提交、不推送，等待 Owner Review**。

**最终停止点**：阶段 A、B 已完成，立即停止。等待 Owner Review 与正式 M4 交付授权。
