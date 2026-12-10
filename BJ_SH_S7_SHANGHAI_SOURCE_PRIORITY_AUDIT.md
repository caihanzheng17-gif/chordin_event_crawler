# BJ-SH-S7 — 上海来源优先级只读审计

- 日期：2026-11-22
- 性质：**只读审计**。未访问网络、未运行真实采集/重建/发布、未修改或新增文件（本报告除外）、未改动 Event Schema/Frozen Core/分类/去重/推荐逻辑、未扩大北京/深圳来源、未使用哈希/文件指纹验收。
- 方法：**从实际仓库重新核实**每个上海来源（adapter/harness/fixtures/tests/真实运行/字段/分布），不直接照抄既有阶段结论；凡「实际读取证据」与「历史报告所述」均显式区分。
- 结论：**首选 上海音乐厅（SMH）** 作为下一阶段完成一次真实运行验证的唯一首选来源。

---

## 0. 方法说明与术语

- **真实运行**：指存在持久化的真实网络采集产物（NDJSON+SQLite，evidence=REAL_RUNTIME）。上海来源中仅 LeYou 有。
- **可运行 harness**：指能以 `audit_log → NDJSON → sqlite_store.rebuild → 推荐` 完整链运行的入口脚本。
- 本报告数字均为**直接读取仓库/运行产物**得到，非引用历史结论。

---

## 1. 来源现状核实表（实际读取）

| 来源 | Adapter | fixtures | 定向测试 | 完整 run harness | 真实运行产物 | 真实可推荐 |
|---|---|---|---|---|---|---|
| LeYou(meet-in-shanghai) | ✅ `leyou_shanghai.py` 413行 | ✅ 16 | ✅ adapter14/detail18/lifecycle4/r2_gate10/m3_e2e10 | ✅ `run_leyou_shanghai.py` | ✅ 11-17, **330 obs** | **0** |
| **上海音乐厅 SMH** | ✅ `shanghai_music_hall.py` 429行 | ✅ 4 | ✅ adapter32 + S1 9 | ✅ `run_shanghai_music_hall.py`（**含 real 模式**） | ❌ 无 | 未实证（fixture 3 条 VERIFIED+CLASSICAL+recommendable） |
| SSO(上海交响) | ✅ `sso.py` 347行 | ✅ 9 | ✅ adapter14 + S2 9 | ✅ `run_sso_offline.py`（**offline-only**） | ❌ 无 | 未实证（fixture 21756 → VERIFIED+CLASSICAL+SOLD_OUT） |
| SHOAC | ✅ `shoac.py` 235行 | ✅ 4 | ✅ adapter22 | ❌（仅 smoke） | ❌ | 无 |
| Anticket | ✅ `anticket.py` 302行 | ✅ 5 | ✅ adapter16 | ❌（仅 smoke） | ❌ | 无 |

（全量测试基线 1421 passed / 3 skipped，来源特定测试全绿，harness/测试健康。）

---

## 2. 各来源真实运行证据（实际读取）

### 2.1 LeYou（唯一有真实运行）
`.m4_s3_s3_leyou_run_20261117/leyou.sqlite`（real run 11-17）：
- crawl_runs：`meet-in-shanghai / ok_with_output / events_emitted=330 / complete`。
- 分布：`data_status` **全 330 = NEEDS_CHECK**；`music_scope` {None:169, CLASSICAL:140, MIXED:6, NON_CLASSICAL:15}；**is_recommendable = 0**。
- **字段完整度（实际解析 event_json，n=330）**：venue 330、name 330、city 307；**event_date 仅 31、start_time 0、program 0、performers 0、ticket_price 0、ticket_status 全 UNKNOWN**。
- 结论：LeYou 真实运行已做，产出 0 可推荐；阻塞点在**真实数据缺日期/时间**（`validate` 6 字段不满足 → 全 NEEDS_CHECK），非分类能力（140 条 CLASSICAL 标题已能分）。`leyou_detail_bridge` 只补 time+price、不补 date/program。

### 2.2 上海音乐厅（SMH）
- `run_shanghai_music_hall.py`：三态收尾链完整；`--offline` 注入 fixture，**非 `--offline` 时调用真实 `smh.id_walk(fetch=None)`，其 `fetch = fetch or fetch_detail`（默认真实 HTTP）** → **harness 自带可用 real 模式**（上线路径当前未纳入交付，但代码已存在）。
- Adapter 输出（S1 测试实证）：date+start_time 具体、city=上海、venue=上海音乐厅、venue_hall 独立、scope=CLASSICAL、data_status=VERIFIED、rec=1 —— **字段完整、可推荐**。
- fixture 3 条 recommendable 事件日期为 2026-08（快照期，已过真实窗 → OUTSIDE_WINDOW）；真实运行 `future_only=True` 会抓取**当前在售未来场次**。

### 2.3 SSO
- `run_sso_offline.py`：**offline-only by construction**——文档与 `_OfflineFixtures` 明确它**从不调用** `sso.fetch_discovery/detail/price/schedule`，无 `--online` 切换。
- Adapter 有真实网络函数：`fetch_discovery()`/`fetch_detail()`/`fetch_price()`/`fetch_schedule()`（均走 `_post`）。
- 数据完整度高：discovery fixture 即带 programId + `startTime "2026-09-18 19:30"` + stadiumName/venueName + cityCode；program 21756 经 detail+price+schedule → `VERIFIED+CLASSICAL+SOLD_OUT+¥80–580`（S2 测试实证）。
- 真实运行需**新写 real 模式 harness**（复用 adapter 的 4 个 fetch 函数）。

### 2.4 SHOAC
- `shoac.py`：`fetch_discovery`(POST) + `fetch_show_detail`(N+1) + `parse_show_detail_to_events`；字段 date/time/venue/price/ticket 齐，**无 program/performers**。
- 无 run harness（仅 smoke）。真实运行需**新写完整 harness**（discovery+N+1 detail + audit/sqlite 链）+ harness 层 `上海市→上海` 归一。
- 附加：标题-only 分类不可靠（芭蕾→CLASSICAL 误分；新年音乐会→None）。

### 2.5 Anticket
- `anticket.py`：`fetch_discovery`/`fetch_detail` 网络函数 + **`parse_program_metadata` 能取到 program（"巴赫"）** —— 有部分音乐元数据；字段 date/time/venue/price/ticket 齐。
- 无 run harness（仅 smoke）。共享票务后端需**场馆 appkey/参数**（多场馆、DISCOVERY=PARTIAL/场馆级）→ 真实运行需新写 harness + 场馆配置。

---

## 3. 主要阻塞点（逐来源）

| 来源 | 主阻塞点 | 阻塞类型 |
|---|---|---|
| LeYou | 真实数据缺日期/时间（31/330 date、0 time）→ 全 NEEDS_CHECK | **数据质量**（源端字段缺失） |
| **SMH** | **无【真实运行证据】**——harness 有 real 模式但从未真实跑 | **运行动作缺失**（无代码阻塞） |
| SSO | 无真实运行；harness **offline-only**，需加 real 模式 | **运行入口缺失**（需少量新代码） |
| SHOAC | 无 run harness；标题分类不可靠；city 需 harness 归一 | **运行入口缺失 + 分类局限** |
| Anticket | 无 run harness；需场馆 appkey 配置 | **运行入口缺失 + 配置** |

结论：SMH 是**唯一「运行动作缺失、无代码阻塞」**的来源；LeYou 的 0 可推荐是**数据质量**（非运行）；SSO/SHOAC/Anticket 是**运行入口缺失**（需新代码）。

---

## 4. 真实推荐潜力判断

- **SMH：高**。适配器输出完整字段（date/time/venue/venue_hall/price/ticket），fixture 已实证 `VERIFIED+CLASSICAL+recommendable`；真实 `id_walk future_only` 抓取当前在售未来场次，**有望直接产出真实 INCLUDED 推荐**。
- **SSO：高但滞后**。数据完整度最高（discovery 自带 date+time），fixture 21756 已实证可推荐；但需先写 real 模式 harness，多一步编码。
- **LeYou：低（已真实跑 0）**。即便补齐运行也已得 0；提升需数据质量/bridge 改造（缺 date/program），非一次真实运行能解决。
- **SHOAC：低**。无音乐元数据 + 分类不可靠 → 即使真实运行也大概率误分/漏分；另需写 harness。
- **Anticket：中**。能取 program 元数据是加分项，但多场馆 appkey 配置复杂度高、DISCOVERY=PARTIAL，真实运行准备成本高。

---

## 5. 最小实施工作量（完成一次真实运行验证）

| 来源 | 需新增代码 | 工作量 | 说明 |
|---|---|---|---|
| **SMH** | **0** | **最低** | 直接用现 harness，不带 `--offline` 跑一次 `id_walk`（real fetch），走既有链 |
| SSO | 少量（~real harness 模式，复用 4 个 fetch 函数） | 中 | 写 real 模式 harness |
| Anticket | 中（harness + 场馆配置） | 中高 | 新写 harness + appkey 参数 |
| SHOAC | 高（harness + 归一 + 分类告警） | 高 | 新写完整 harness，产出不可靠 |
| LeYou | 高（数据质量/bridge 改造） | 高 | 已真实跑 0，非运行问题 |

**SMH 是唯一「最小改动（0 行新代码）即可完成一次真实运行」** 的上海来源。

---

## 6. 唯一首选来源及理由

**首选：上海音乐厅（SMH，凯迪拉克·上海音乐厅）**

理由（依任务优先考量，逐条）：
1. **已有完整 adapter + harness，且 harness 自带可用 real 模式**——是五个来源中唯一「真实运行 = 直接跑现 harness 不带 `--offline`、无需新代码」的来源。
2. **近期演出数据可获取**：`id_walk(start=…, future_only=True)` 抓取当前在售未来场次，`--today` 控窗。
3. **能提供较完整的演出信息**：adapter 产出 date+time+venue+venue_hall+price+ticket，fixture 已实证 `VERIFIED+CLASSICAL+recommendable`。
4. **最小改动即可完成一次真实运行验证**：0 行新代码。
5. **有望产生实际 INCLUDED 推荐事件**：真实在售场次经完整字段 → VERIFIED+CLASSICAL → 推荐窗内 INCLUDED 可能性高（区别于 LeYou 已实证 0）。

> 备注（非测试数量驱动）：SMH 测试数（32+9）不是首要依据，而是「real 模式已存在 + 字段完整 + 0 代码」三层证据。

---

## 7. 其他来源暂缓的理由

- **LeYou**：已真实运行 0 可推荐，阻塞为源端缺日期/时间（数据质量），不是「补一次真实运行」能解决；价值提升需 bridge/数据改造专项，暂缓（非新真实运行候选）。
- **SSO**：数据完整度高、潜力大，但 harness **offline-only**，真实运行需先写 real 模式 harness（多一步编码）；作为 SMH 之后的次选。
- **Anticket**：能取 program 元数据是加分，但无 harness + 多场馆 appkey 配置复杂 + DISCOVERY=PARTIAL，真实运行准备成本高于 SMH/SSO，暂缓。
- **SHOAC**：无 run harness + 无音乐元数据 + 标题分类不可靠（芭蕾误分/新年音乐会漏分），即便真实运行推荐价值与可信度低，暂缓。

---

## 8. 最终结论和建议下一步

**最终结论：优先对 上海音乐厅（SMH） 完成一次真实运行验证。**

建议下一步（仅供后续授权，非本次执行）：
1. **对 SMH 跑一次真实运行**：直接调用现成 `run_shanghai_music_hall.py`（不带 `--offline`），`--audit-dir`/`--out` 用全新隔离目录，`--start`/`--empty-limit` 按 adapter 语义，走三态收尾 + rebuild，产出真实 NDJSON+SQLite（REAL_RUNTIME）。
2. 真实产物汇入推荐前：按 S6-1 发布模式（`publish()` 接缝 + 隔离根）跑一次重建，核对真实 INCLUDED 是否出现上海条目。
3. 若 SMH 真实可推荐达标，再评估 SSO（需先补 real 模式 harness）作为上海第二来源；LeYou/SHOAC/Anticket 暂缓。

**本任务仅授权只读审计，未授权实施、真实采集或发布。** 未改任何文件/数据/逻辑。
