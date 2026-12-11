# M7 — SHOAC 最小实施准备审查 / 实施方案

- 日期：2026-11-25
- 性质：**代码只读检查 + 实施方案整理**。未修改任何代码/测试/配置/正式数据；未运行正式采集/未发布；未写正式 SQLite；未改 Review Layer、分类器或其他冻结模块；未扩大到其他来源。
- 依据：`M7_SHOAC_MINIMAL_ADAPTER_EVALUATION.md`、`sources/shoac.py`、`pipeline/review_log.py`、`scripts/review_candidates.py`、`scripts/record_decision.py`、`scripts/run_*.py`、`pipeline/candidate_index.py`、`pipeline/recommend.py`、`scripts/run_m4_s3_recommendations.py`、`scripts/publish_m4_s3_current.py`。
- 关键事实：**所有结论均来自本次对实际代码的逐项核对，不依据此前评估报告推断**。

---

## 0. 结论（判定先行）

# `READY_WITH_CONCERNS`

- **数据/适配器层面**：`sources/shoac.py` 已实现除 `source_url` 外的全部接入逻辑（Discovery / projectId 详情 / 一 session 一 Event / 场次字段 / venue-hall 覆写 + event_id 重算 + re-validate）。**真正缺失仅两处**：① `source_url=""`（line 176，需改为官方 PC 路由）；② **无 `run_shoac.py` 运行时入口**——现有适配器从未接入主链，无法自行产出正式交付（需补一个沿用既有 `run_*.py` 模式的入口脚本）。
- **Review Layer 层面**：现有 DECIDE/REVOKE **不是处理三条合唱误判的工具**，且**不接入任何推荐排除**——详见 §2。按任务边界**不再设计新规则层**，该三条将如实保留 CLASSICAL 进入（见 §2.4「接受为已知限制」）。
- **放行前需产品定夺 2 个口径**：①②见 §6。

---

## 一、检查现有适配器 `sources/shoac.py`（对照任务逐项）

| # | 检查项 | 代码证据 | 状态 |
|---|---|---|---|
| 1 | Discovery 已实现 | `discover()`（line 87）解析 `data.records[]`，保留 `projectId`+`productId`（line 97-104） | ✅ |
| 2 | 用 projectId 而非 productId 请求详情 | `fetch_show_detail(project_id)`（line 226）/ `fetch_show_detail` 仅收 project_id；`discover` 同时存两 id；测试 `test_show_detail_uses_project_id_not_product_id` 断言 "projectId, never productId" | ✅ |
| 3 | 展开 `showInfoDetailList` 一场一个 Event | `parse_show_detail_to_events`（line 157）逐 `for s in sessions` 生成 Event；测试 `test_one_session_becomes_one_event` / `test_three_sessions_become_three_events` | ✅ |
| 4 | 日期/时间/场馆/厅/票价/售票态映射 | `_parse_show_datetime(showTime)`（line 111）；`venue <- placeCname`、`venue_hall <- venueName`（line 194-195）；`_format_price_range(ticketPriceList)`→`¥min-max`（line 141）；`showStatusName`→ticket_status（`raw_ticket_status`，line 183） | ✅ |
| 5 | 多场次分别生成 Event | line 170-207 `for s in sessions` → 每场 append；测试 `test_three_sessions_become_three_events` | ✅ |
| 6 | 场馆/厅覆写后重算 event_id + 重新验证 | line 196-201：`make_event_id(...)` 后 `validate(event)` | ✅ |
| 7 | `source_url` 当前为空；改动位置 | line 176 `source_url=""`（注释 "no stable, verified official page URL to point at (see task §16)"）；`BASE_URL` 定义于 line 62 | ⚠️ **需改** |

**Task 1 结论**：适配器侧唯一功能性缺口 = **`source_url` 为空**。最小改动 = 在 `parse_show_detail_to_events` 生成 Event 时把 `source_url` 置为 `f"{BASE_URL}/detail?projectId={discovered.project_id}"`（官方 PC 详情路由，见 M7 评估 §1）。

> 补充（不属"缺失"，但属"缺主链入口"）：`scripts/` 下**无 `run_shoac.py`**（仅有 `shoac_smoke.py`）。对照其它来源（SSO/上海音乐厅/NCPA 均有 `run_*.py`），SHOAC 从未经主链采集 → 无 NDJSON/SQLite 输出，`run_m4_s3_recommendations.py` 与 `publish_m4_s3_current.py` 无法消费它。**要产出正式交付必须新增运行时入口**（见 §3，属既有模式的新文件，非新框架/防御层）。

---

## 二、Review Layer 处理能力（DECIDE / REVOKE）

### 2.1 能排除指定候选的推荐资格吗？ — ❌ 否
`is_recommendable(event)`（`recommend.py:29`）＝ `VERIFIED and music_scope==CLASSICAL`，无任何"手写排除/候选排除"钩子。推荐交付主链 `run_m4_s3_recommendations.py`（CSV `WHERE e.is_recommendable = 1` + `recommendation_filter.filter_recommendations`）**不导入也不消费 `review_log`/`candidate_index`**。DECIDE/REVOKE 账本只被 `review_candidates.py`/`record_decision.py`/`review_summary.py`/`view_review_history.py`/`decision_report.py` 等**历史/报表 CLI** 读取——是独立的人类审计账本，**不反向影响推荐 INCLUDE/EXCLUDE**。

### 2.2 能准确定位到 SHOAC 对应事件吗？ — 部分（仅限跨源候选）
账本候选键 `candidate_key = (snapshot_sha, obs_a, obs_b, reason)`，obs_a/obs_b 是**两条观察**（跨来源/跨 run 的同一事件候选），reason ∈ {EXACT_MATCH, PROBABLE_DUPLICATE, BRIDGE_ARTIST_ALIAS}（`review_log.py:21`）。候选由 `candidate_index` 生成：**只有同一规范 F-id（EXACT_MATCH）或冻结模糊判重（PROBABLE_DUPLICATE）的跨来源/跨 run 观察对**才会成为候选；**单一来源自身的 P-id 相等明示"不作为候选"**（`candidate_index.py:19-22, 197-198`）。

### 2.3 会影响其他来源的同场事件吗？ / 要改接口吗？
- 若某 SHOAC 事件确与另一来源同场（如东艺承办的 SPO 柴科夫斯基/拉赫玛尼诺夫之夜，与 SPO/SSO 来源同场），它**能**作为跨源候选在账本中记录/审核——但正如 §2.1，**该审核不影响任何来源的推荐 INCLUDE**。
- 无需改接口；账本接口冻结。

### 2.4 三条合唱误判（星河旅馆·彩虹 / 向未来·春天少年 / 花样年华·成都爱乐）— ❌ Review Layer 不适合
- 三者是**单一来源 SHOAC 事件**，因 `music_scope` 标题命中 `合唱` 表单词被判 CLASSICAL——是**单源分类误判（False Positive）**，**不是跨源同一事件候选**（无 obs_b 对）。
- 因此：① 三者**进不了候选账本**（不满足跨源候选定义）；② 即便能进，账本本就不驱动推荐排除。
- 按任务边界「不得在适配器篡改 `music_scope`」「不得设计新规则层」「不改分类器」→ **正确处置 = 保留原始分类结果，接受其按 CLASSICAL + VERIFIED 进入推荐**，作为**已知/接受限制**记录，交由产品侧未来决定（如改 composit 提示口径或单独的城市级口径）。本实施方案**不为此改任何层**。

> 民乐（海上雅乐系列）沿用既有 R1-B 口径（民乐=CLASSICAL），不重议不改分类器。

---

## 三、最小实施方案

**原则**：优先复用 `sources/shoac.py`；只补真正缺失的 ②`source_url` 与 ②主链入口脚本（`run_shoac.py`，沿用 `run_sso_offline.py` 三状态收尾 + audit_log + sqlite_store.rebuild 的既有模式）。不新增框架/防御层；不改 Event Schema / Frozen Core / 分类器 / 全局 dedup / Review Layer / 其它来源 / 既有交付。

### 3.1 预计需要修改 / 新增的文件
| 文件 | 动作 | 必要修改 |
|---|---|---|
| `chordin_event_crawler/sources/shoac.py` | **改（1 行）** | line 176 `source_url=""` → `source_url=f"{BASE_URL}/detail?projectId={discovered.project_id}"`（保留原始分类、保留程序/演奏者留空、保留 venue/hall 覆写） |
| `chordin_event_crawler/scripts/run_shoac.py` | **新增** | 沿用 `run_sso_offline.py`/`run_shanghai_music_hall.py` 模式：`discover()` → 对每 `DiscoveredShow` `fetch_show_detail(project_id)` → `parse_show_detail_to_events()` → `audit_log.start/append_event/finish` 三状态 → `sqlite_store.rebuild`。默认 OFFLINE（fixtures 注入）、可选 `--real`。**不**新建抽象层/`run_source`。 |
| `chordin_event_crawler/sources/__init__.py` | 不改 | SHOAC 已导出 |

### 3.2 需要修改的文件（明确列出）
- `sources/shoac.py`：**仅 `source_url` 一行**（line 176）。不改 id 命名空间、不改 `venue/hall`、不改 `make_event_id`/`validate`、不改 `music_scope`、不加防御。
- `scripts/run_shoac.py`：新增（无既有文件被改动）。
- （如需 fixtures）`fixtures/shoac/`：可为离线段提供 discovery + 多/单 session 详情 fixture（新增，不改既有 fixture）。

### 3.3 不需要修改的文件
- `pipeline/classify.py`、`pipeline/validate.py`、`pipeline/dedup*.py`、`pipeline/recommend.py`、`pipeline/recommendation_filter.py`、`pipeline/audit_log.py`、`pipeline/sqlite_store.py`、Event Schema、候选/Review Layer（`candidate_index`/`candidate_export`/`review_log`/`record_decision` 等）、`run_m4_s3_recommendations.py`、`publish_m4_s3_current.py`、`attach_same_event_hints_m4_s3_current.py`——**一律不动（多为 FROZEN）**。

### 3.4 最小测试范围
- `test_shoac_adapter.py`：既有 258 行单测**保持全绿**（0 回归）。新增 1–2 断言：`source_url == f"/detail?projectId={project_id}"` 且纳入 `make_event_id` 指纹（验证 source_url 参与指纹——注意：`make_event_id` 已把 `source_url` 作为指纹输入，见 `shoac.py:199` 与 `build_event`，因此改 source_url 会改变 event_id；须确认这是预期且不与其他来源同场碰撞）。
- `run_shoac.py` 离线段冒烟：offline fixtures 跑通三状态、audit NDJSON 生成、sqlite rebuild PASS。
- 全量既有套件回归（确保新脚本/fixtures 不破坏其它 test）。

### 3.5 接入后如何通过现有主链产生正式交付
1. `PYTHONUTF8=1 python scripts/run_shoac.py [--real]` → 生成 SHOAC 的 audit NDJSON（`source=SHOAC`）并 rebuild 出 SQLite（`is_recommendable` 由 frozen `recommend.py` 判定：VERIFIED+CLASSICAL）。
2. 以 `--input SHOAC=REAL_RUNTIME=<shoac_ndjson>`（必要时与其它来源 `--input` 并列）调用既有 `run_m4_s3_recommendations.py` → 产出 `m4_s3_recommendations.csv`（经 `recommendation_filter` 的 INCLUDE + ticket_saleable 判定）。
3. 以既有 `publish_m4_s3_current.py` 门控 `rebuild==PASS` → 生成 `M4_S3_RUNS/<delivery_id>/` 归档 + `inputs/` 审计副本 + 指针，产生正式交付。
- **无任何新 infra**：SHOAC 一旦跑出 NDJSON，即与其它来源同构进入既有推荐/发布链。

---

## 四、交付与合规

- 预计正式交付将由 SHOAC NDJSON 经既有主链产生；30 天窗预计可新增 VERIFIED+CLASSICAL 候选（见评估报告 ≈11–13，属该链下游自然结果，本方案不承诺/不注入数量）。
- 未授权项全部未执行：未改代码/测试/配置/数据；未写正式 SQLite；未真实采集/发布；未改 Review Layer/分类器/冻结模块；未扩他源。

---

## 五、尚未解决问题（放行前需产品定夺）
1. **source_url 语义口径**：采用 `/detail?projectId=`（SPA 无 SSR）→ 接受"官方规范路由、可跳转、不可离线解析"；若产品要求离线可解析则置空。推荐前者（对应 M5-S1 actionable-fields）。
2. **合唱误判接受度**：星河旅馆/春天少年/花样年华 将如实以 CLASSICAL+VERIFIED 进入推荐（Review Layer 无法且不驱动排除，且边界禁新增规则层）→ 需产品书面接受该 3–4 项噪音，或后续由产品立项单独规则。
3. **source_url 变化对 event_id 的影响确认**：source_url 入指纹，改后 SHOAC 事件 event_id 将变化——需确认不与其它来源/历史交付的 F-id 断言冲突（回归覆盖）。

---

## 六、最终结论

# `READY_WITH_CONCERNS`

可进入开发的最小范围已明确且极小：**`sources/shoac.py` 补 1 行 source_url + 新增 `run_shoac.py`（既有模式）+ fixtures + 定向测试**。Concern：① 主链入口缺失需补新脚本（工作量虽小但属新增运行时入口）；② Review Layer 无法处理合唱误判，该批事件将如实进入，需产品口径；③ source_url 入 event_id 指纹的影响需回归确认。除上述外无未覆盖项。

本任务到方案报告为止。未改任何实现/数据，未发布。已停止，等待独立审查与后续授权。
