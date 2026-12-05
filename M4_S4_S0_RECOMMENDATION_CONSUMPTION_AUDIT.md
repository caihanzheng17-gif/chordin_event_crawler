# M4-S4-S0 — 推荐结果消费层只读调查

**任务性质：** 只读调查，不实施
**日期：** 2026-11-17
**依据：** 仅使用实际检查到的工程证据；未修改任何代码/测试/配置/数据；未做哈希/字节/行数核验；未执行网络采集。
**结论基调：** 依据 `GLOBAL_PRODUCT_GAP_ANALYSIS.md`（GSA-01）§5「方向 D」的既有判定（无展示层、优先级低、依赖方向 A/B），本调查的实测结果与该判定一致。

---

## 一、当前产品消费入口的实际情况

**结论：工程中不存在任何用户侧应用、前端、Web/API 服务或推荐结果消费入口。这是被明确记录、刻意延后的能力，而非缺失后再发现的空白。**

实测证据：

1. **无 Web 框架 / 无服务进程。** 对 `chordin_event_crawler/` 与 `scripts/` 全量 grep `flask|fastapi|django|aiohttp|uvicorn|bottle|tornado|WSGI|ASGI|http.server|socketserver`：无任何 import（仅命中测试文件 docstring 中提及的来源网站 URL，非框架代码）。仓库根目录无 `.py` 入口，无 `app/`、`api/`、`server` 目录。

2. **无前端资产。** 全仓扫描 `*.html` / `*.vue` / `*.jsx` / `*.tsx` / `*app*` / `*api*`：命中的 `.html` 与 `tmp_*.js` 全部位于 `_recon_*`、`beijing_recon`、`bjrecon` 等侦察目录，是**第三方来源网站**的抓取快照（SZSO、北京票务方等），不属于 Chordins 自身的用户界面。仓库内不存在 Chordins 自有的任何展示/前端文件。

3. **产品差距文档已明示。** `GLOBAL_PRODUCT_GAP_ANALYSIS.md`（GSA-01，2026-11 定稿）：
   - §5 方向 D「产品展示与用户消费」：**「当前状态：无用户界面/展示层；数据以 NDJSON/SQLite/CLI 报告存在。」**并标优先级**低（最后）**，前置依赖为方向 A（可查询数据池）→ 方向 B（推荐正确性）。
   - §3 G5（人工审查/决策闭环）：**「决策影响后续产品消费 ❌（无下游消费方）」**——即包括推荐/审查决策在内，当前**没有任何下游消费方**。

4. **全部入口为 CLI/文件产出。** 仓库实际消费方式仅有：`scripts/run_m4_s2_read_path.py`、`scripts/run_m4_s3_recommendations.py`（写 CSV+JSON manifest）、`rebuild_sqlite.py`（写 SQLite）、`export_candidates.py` / `review_summary.py` / `view_review_history.py` / `review_candidates.py`（写 JSON/CSV 或打印人类可读文本）。均为离线、单次、文件式交付，非持续服务。

> 说明：上述均为“只读”判定，不代表“能力应永远停留在文件层”，而是**当前真实状态**是：没有可直接面向用户的消费入口。

---

## 二、推荐脚本的真实输入、输出及字段情况

脚本：`scripts/run_m4_s3_recommendations.py`（M4-S3-S1 冻结产物；S4 联合验证已实测运行，见 `.m4_s3_s4_joint_validation_20261117/recommendations/`）。

**输入：**
- CLI：重复 `--input source=evidence_level=path`（形如 `szyyt=REAL_RUNTIME=<path>.ndjson`）；`--output-dir` 指定全新输出目录。
- 若不传 `--input`，默认回退到两份 SZYYT 历史 REAL_RUNTIME NDJSON 的 glob。
- 内部流程：`run_m4_s2_read_path.inspect_inputs`（run_id 唯一性闸门 + 跨来源 F-id 证据表）→ 复制输入到临时目录 → 共享 `sqlite_store.rebuild`（不重写任何 SQLite/NDJSON 逻辑）→ 只读读 `events` 投影中 `is_recommendable=1` 的行（含完整 `event_json`）→ `pipeline.recommendation_filter.filter_recommendations` → 写 CSV + manifest。临时目录用后即删。

**输出（两个文件，实测自 S4 产物）：**
1. `m4_s3_recommendations.csv` — 20 列，UTF-8 BOM，`csv` 模块写出：
   `source,evidence_level,event_id,event_date,event_time,city,venue,event_name,music_scope,data_status,ticket_status,program,performers,is_recommendable,latest_obs_id,recommendation_status,review_reason,ticket_label,ticket_saleable`
   （其中末 5 列 `recommendation_status / review_reason / ticket_label / ticket_saleable` 由 `recommendation_filter` 附加；`latest_obs_id` 为内部审计主键。）
2. `m4_s3_manifest.json` — 结构化元数据：`inputs`（路径/来源/证据等级）、`run_id_conflicts`、`cross_source_fid_groups`、`local_today`、`rebuild`（PASS/STOPPED）、`counts{run/reco/observations/events/recommendable_rows}`、`status_counts`、`on_sale_subset_count`、`warnings`。

**推荐状态取值（`recommendation_status`）：** `INCLUDED | OUTSIDE_WINDOW | NEEDS_REVIEW | CROSSOVER_REVIEW`；`ticket_label` 中英文映射（如 ON_SALE→来源报告可售、UNKNOWN→票务未知、FREE_RESERVATION→需预约）；`ticket_saleable` 仅 ON_SALE 为真。

**决策语义（`recommendation_filter`，只读、不回写）：** 30 天窗口含今天与第 30 天；UNKNOWN 票务进主列表；FREE_RESERVATION 独立不入可售子集；艺术家+节目双证据才 CROSSOVER_REVIEW；缺失/冲突证据 → NEEDS_REVIEW。不回写 `music_scope/data_status/is_recommendable`，不改 Event schema。

---

## 三、可直接用于用户展示的字段（实测）

推荐 CSV 各列与 Event V1.1（`models/event.py`，20 字段冻结 schema）的对应及“可否直接展示”判定：

可直接展示（已归一化、用户可读）：
- `event_name`（演出名）
- `event_date`（ISO `YYYY-MM-DD`）、`event_time`（`HH:MM`，或 `待公布`）
- `city`、`venue`（场馆名）、（`venue_hall` 在 event_json 中，CSV 未单列）
- `performers`（出演者）、`program`（节目单）——CSV 已带全文
- `ticket_status` + `ticket_label`（中文票务标签）、`ticket_price`（在 event_json 中保存为字符串，CSV 未单列）
- `music_scope`、`data_status`、`recommendation_status`、`review_reason`（面向运营/人工复核的可读提示）
- `source`（来源标识）、`evidence_level`

不宜直接对外暴露但可佐证（内部/审计字段）：
- `event_id`（指纹）、`latest_obs_id`、`is_recommendable`（布尔）、`evidence_level`（REAL_RUNTIME 等证据分级）——可留作下游校验/日志，不必渲染给普通用户。

需注意的展示前限制（诚实标注，非能力缺失）：
- `event_json` 中还有 `venue_hall / conductor / soloists / ticket_price / source_url / event_status` 等字段在 CSV 主表中未逐列展开，但 `read_recommendable_rows` 已把完整 `event_json` 读入，CSV 仅摘录了其中几列——若展示需要这些，须从 SQLite `events.event_json` 读取，或在下游扩展 CSV 列（本调查不实施）。
- 一个字段的“可读”不等于“可直接上线展示”；`data_status=NEEDS_CHECK` 的事件仍可被推荐（UNKNOWN 恕不自动过滤），展示层需决定是否对用户标注数据未核验。这是产品决策，非技术阻塞。

---

## 四、从现有推荐结果到「用户可查看的演出列表」实际缺少的环节

按**最小缺口**客观列出（基于实测，不臆测）：

1. **没有“查询/视图”能力对外的复用点。** 当前对外的形态只有：NDJSON（审计原语）、三表 SQLite 投影、CSV/JSON 文件。没有把“推荐结果”以**结构化可查询接口（API/视图/格式化列表）**暴露给任何用户进程的环节。SQLite `events` 表已含推荐相关列但**无路由到用户的通道**。

2. **没有渲染/展示层。** 无 HTML/前端/App/模板/接口序列化器。即便 CSV 字段齐全，也无人脸（用户界面）去消费它。

3. **没有“推荐结果交付物”的稳定发布时间/定版语义。** 现在是“跑一次出一份 CSV”，每次运行产生新的 `output-dir` 与新的 `latest_obs_id/observed_at`；若要给用户看“今天的推荐”，需要一个**可重复命名的当前推荐视图/快照**（如 `m4_s3_recommendations.csv` 被复用到同一稳定路径），以及“何时视为当前推荐”的约定。这是流程约定而非代码阻塞。

4. **（存在但非阻却）字段补全。** 如需展示 `ticket_price/venue_hall/conductor/soloists/source_url`，下游消费需从 `events.event_json` 提取或扩列——成本小，是扩展项不是缺失项。

5. **（明确不做且本次不实施）** UI 重构、排序、个性化、跨来源实体合并。跨来源合并尤其**不可在消费层擅自做**：M4-S3/S4 已实测同一真实演出（SZSO 与 SZYYT 双采集，如「海之交响」「布鲁克纳的浪漫」）为**两个不同 F-id、两行独立事件**，未做跨源 merge；这是 Frozen Core identity 的源作用域语义。展示层如需“并集去重”，必须先由负责人立项（跨源实体合并），不在本调查范围内建议直接实施。

---

## 五、可复用模块与明确缺失项

**可直接复用（已冻结/已验证，避免重复建设）：**
- `pipeline/recommendation_filter.py`（M4-S3-S1 冻结）：整个推荐判定（窗口、票务分层、跨界双证据）——消费层**只需消费其结果，不需重写判定**。
- `pipeline/sqlite_store.py` + `scripts/rebuild_sqlite.py`：三表投影（crawl_runs/observations/events），是读推荐结果的权威数据源。
- `scripts/run_m4_s3_recommendations.py`：已把“rebuild → 读推荐行 → 判定 → 写 CSV/manifest”串成现成入口，消费层可直接在其 `run()` 之上取 `enriched` 数据。
- `scripts/run_m4_s2_read_path.py`：`inspect_inputs` 闸门（run_id 唯一性 / 跨源 F-id 证据）可复用于任何多源输入的入口守卫。
- `pipeline/recommend.py`：`is_recommendable` 的判定来源（VERIFIED∧CLASSICAL 等），已内嵌于投影列。
- 审查/决策工具链（`candidate_export.py`、`review_log.py`、`record_decision.py`、`decision_report.py`、`review_summary.py`、`view_review_history.py`）：可靠近“人工复核 → 决策 → 持久化”的运营侧消费，但注意 G5 明示其**尚无真实候选数据端到端填充、且无下游消费方**——复用需先补真实数据流。

**明确缺失项（需新建，无现成替代）：**
- 面向用户的查询/展示接口层（API 或可被前端消费的结构化只读视图）。
- 前端/展示实现（或最小“列表渲染”入口）。
- “当前推荐”的稳定交付物命名/发布时间约定（流程层）。
- （如需）真实候选数据→审查→决策→下游消费的闭环填充（见 G5）。

---

## 六、最小后续实施建议（供 M4-S4-S1 设计参考，本调查不实施）

按依赖顺序，推荐的最小切片：

1. **先把“当前推荐”固化为一个稳定、可命名的只读交付物**：复用 `run_m4_s3_recommendations.run(...)`，将结果写入**稳定路径**（如 `M4_S3_validation_output/m4_s3_recommendations.csv` 被覆盖式刷新或版本化目录），并固定 `local_today` 语义（S4 已用显式 `local_today=2026-11-17` 论证了可复现性）。这是零业务语义变更、纯交付方式的收敛。
2. **提供只读“推荐列表查询视图”**：以 SQLite `events` 投影为数据源，暴露最小结构化接口（如一个只读函数/CLI 输出 JSON 列表，或轻量查询视图），字段取自 CSV/SQLite。不建 Web 服务、不建 UI——除非负责人明确要求展示形态。
3. **展示需要时补全可选字段**（`ticket_price/venue_hall/conductor/soloists/source_url`）从 `event_json` 提取——扩展项。
4. **把“人工复核决定”接入**（复用现有 review/decision 工具）：先让真实候选数据流经审查闭环，再谈其影响消费——这是 G5 的独立工作，建议作为后续而非 S1 首切。

**不建议现在实施的内容及原因：**
- **Web 服务/前端 UI**：GSA-01 §5 已标方向 D 为最低优先级，且要求先有方向 A（多源数据池）与方向 B（推荐正确性）支撑。当前多源推荐已可产出（S3-S4），但展示是“最后一公里”，在没有数据质量/进程化定版前过早投入 UI，输入不可信。不建议在 S1 建服务。
- **跨来源实体合并**：Frozen Core identity 为源作用域；擅自合并会破坏 M4-S3 冻结的“不合并”诚实语义，并覆盖已验证的“同真实事件跨源不 merge”结论。必须负责人独立立项。
- **个性化/排序/推荐算法扩展**：非“最小路径”；且 M4-S3 冻结为“不排名、不个性化”的既定产品规则，改它须另立决策。
- **为未证实的问题加防御性设计**：如“并发写 SQLite”“多用户会话”等，当前无任何并发/外部消费者证据，不为此增设抽象。

---

## 七、是否具备进入 M4-S4-S1 最小实施设计的条件

**具备（在限定边界内）。** 依据实测：

- **数据/判定侧已冻结且有真实样本**：M4-S3 FROZEN（PASS_WITH_CONCERNS）；`run_m4_s3_recommendations.py`、`recommendation_filter`、`sqlite_store` 均为冻结/已验证实现，并在 S4 用五份 REAL_RUNTIME、显式 `local_today=2026-11-17` 实测产出 20 列 CSV + manifest（INCLUDED=10 / OUTSIDE_WINDOW=22 / ON_SALE 子集=2）。
- **缺的只是“消费形态”，非“判定能力”**：判定与投影完整；缺口收敛为“稳定交付物命定 + 可选只读查询/展示”，无技术未解之谜。
- **边界清晰**：只要 M4-S4-S1 限定为“只读消费层 / 交付物收敛”，不触碰 Frozen Core、不做跨源合并、不建 Web 服务，就具备最小设计条件。

**限定条件：** 若 M4-S4-S1 被要求“直接做用户可访问的 UI/Web 服务”，则超出本调查确认的最小路径，需负责人先定展示形态并先立方向 A/B 前提——本调查不建议在 S1 直接实施服务层。

---

## 附：本调查未触及的边界重申

- 未修改任何代码/测试/配置/数据；未改 Event V1.1、Frozen Core 7/7、M4-S2、M4-S3。
- 未新增依赖、未安装软件、未执行网络采集。
- 未做哈希/字节/行数核验。
- 本报告只陈述实测到的“已有能力”，未把“规划能力”描述为“已有能力”（如 Web/UI 一律标为缺失/延后，而非存在）。
