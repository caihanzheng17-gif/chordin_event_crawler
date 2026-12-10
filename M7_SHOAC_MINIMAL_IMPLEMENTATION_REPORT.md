# M7 — SHOAC 最小接入实施报告

- 日期：2026-11-25
- 性质：**实施完成，未发布**。已按授权完成 `sources/shoac.py` 的 `source_url` 一行改动、新增 `scripts/run_shoac.py` 主链入口、补充 fixtures 与定向测试。**未运行正式 publish，未修改 `current_run.json`，未覆盖正式 delivery，未扩及其他来源。**
- 依据：`M7_SHOAC_MINIMAL_IMPLEMENTATION_PLAN.md`（本报告为实现该方案的执行记录）。

---

## 一、修改 / 新增的文件

| 文件 | 动作 | 内容 |
|---|---|---|
| `chordin_event_crawler/sources/shoac.py` | **改（source_url 一行，line 176/180）** | `source_url=""` → `f"{BASE_URL}/detail?projectId={discovered.project_id}"`（官方 PC 详情路由；用 Discovery 的 `projectId`，**不用** `productId`）。逐场 Event 构建逻辑、venue/hall 覆写、event_id 重算 + re-validate、`music_scope` 保留原始分类结果，全部保持原样。 |
| `chordin_event_crawler/scripts/run_shoac.py` | **新增** | 主链运行时入口。沿用 `run_sso_offline.py`/`run_shanghai_music_hall.py` 模式：`discover()` → 逐 `DiscoveredShow` `parse_show_detail_to_events()` → `audit_log.start/append_event/finish` 三状态收尾（State A/B/C）→ `sqlite_store.rebuild()`。默认 **OFFLINE**（注入 `fixtures/shoac/`，零网络），可选 `--real`（调用真实网络，单独执行）。未建抽象层 / `run_source`，未改任何既有文件。 |
| `chordin_event_crawler/fixtures/shoac/discovery.json` | **新增** | 离线 Discovery 载荷（含 `projectId`+`productId` 双命名空间、跨年专场等行）。 |
| `chordin_event_crawler/fixtures/shoac/detail_1291426021638946816.json` | **新增** | 该项目详情的多场次（3 session）载荷，供离线 seam 按文件名 projectId 键控。 |
| `chordin_event_crawler/tests/test_shoac_adapter.py` | **新增 M7 段** | 新增 5 个定向断言：`source_url` 用官方 PC 路由 + projectId（非 productId）、逐 rebuild 稳定、多场次各自携带 projectId source_url、`source_url` 不参与跨源 F-id 扰动（改 source_url 不改 event_id 的回归保证）。 |

未改动：Event Schema、Frozen Core 7 文件、分类器、全局 dedup、Review Layer、其它来源适配器、现有推荐/发布逻辑、`run_m4_s3_recommendations.py`、`publish_m4_s3_current.py`、`current_run.json`。

---

## 二、实际执行的测试及结果

1. **SHOAC 定向离线测试**：`pytest tests/test_shoac_adapter.py -q` → **26 passed**（含既有用例 21 + M7 source_url 相关 5）。
2. **run_shoac.py 离线段端到端**：`run_shoac.py --audit-dir <tmp>/audit --out <tmp>/out.db`（OFFLINE，fixtures 注入）
   - RUN_ID `917aa8a402624fdaaa1fc6b3127e396b`，NDJSON 生成，`EVENTS_RECORDED=3`，`DISCOVERY=UNKNOWN`（Route A 诚实），`REBUILD_STATUS=OK`（runs_rebuilt=1 / observations=3 / events_projected=3）。
   - SQLite 三表吻合：`crawl_runs=1`、`observations=3`、`events=3`，无 skip/无损坏。
3. **既有回归套件**：`pytest -q` → **1449 passed / 3 skipped / 1 failed**。
   - 唯一失败：`test_m4_s4_s2_read_current.py::test_success_via_frozen_publisher`——位于**冻结发布层**，属**改动前即存在的既有失败**（`on_sale_observed` 计数窗口与"今天"日期漂移相关），在 M7 授权范围之外，**未修改**。
   - 定向相关回归：`pytest -k "dedup or recommend or build_event or classify"` → **241 passed**，确认 `source_url` 入指纹不扰动跨源 dedup / 推荐逻辑。

---

## 三、真实采集是否执行

**未执行。** 本次仅完成离线验证；`run_shoac.py --real` 为可选开关，默认 OFF，未调用真实网络。按授权要求，真实采集如需执行将单独进行并另行报告，不与离线测试混为一谈。

---

## 四、source_url 与 Event ID 验证结果

离线段实测（3 场次）逐场 NDJSON 行 / SQLite events 投影：

| event_id | source_url | event_date | venue | venue_hall | ticket_status | data_status | music_scope |
|---|---|---|---|---|---|---|---|
| `3f3efb5bc15451b4` | `https://www.shoac.com.cn/detail?projectId=1291426021638946816` | 2026-09-20 | 上海东方艺术中心 | 东方音乐厅 | ON_SALE | NEEDS_CHECK | (来自分类器, 保留) |
| `db7196fb1b6af79a` | 同上 | 2026-09-21 | 上海东方艺术中心 | 东方音乐厅 | ON_SALE | NEEDS_CHECK | (同上) |
| `b3743d936c317917` | 同上 | 2026-09-22 | 上海东方艺术中心 | 东方音乐厅 | ON_SALE | NEEDS_CHECK | (同上) |

- **source_url**：精确采用官方 PC 路由 `https://www.shoac.com.cn/detail?projectId={projectId}`，用 Discovery `projectId`（`1291426021638946816`），**未混入** `productId`（`9831900`）。多场次同项目共用同一详情页 URL。
- **Event ID 指纹**：一 session 一 Event、one distinct event_id，3 场日期互异无碰撞。回归确认：`source_url` 虽入 `make_event_id` 指纹输入，但完整 SHOAC session 具备 date+time+city+venue+name 全部 F-id 字段，`make_event_id` 生成的 F-id **排除 source/source_url**；定向测试证明「仅改 source_url 不改 event_id」，`source_url` 改动**不扰动既有跨源 F-id 身份 / dedup**。
- **数据状态**：因 SHOAC 不强结构化曲目/演奏者 → 本项目（multi-session 详情无 music 元数据）为 `NEEDS_CHECK`，`is_recommendable=0`，诚实不伪造。

---

## 五、已知限制及未解决问题

1. **三条合唱误判（星河旅馆·彩虹 / 向未来·春天少年 / 花样年华·成都爱乐）**：按已确认产品口径**如实保留原始分类（CLASSICAL + VERIFIED）进入推荐**，本实施**未**通过适配器篡改 `music_scope`、未加临时过滤规则、未设计新规则层。这是**已知/接受限制**，仅供产品侧未来单独立项改进。
2. **真实采集未执行**：`--real` 采集、跨源同场重叠实测（东艺承办 SPO 柴科夫斯基/拉赫玛尼诺夫与 SPO/SSO 同场）留待后续单独执行与报告。
3. **frozen_publisher 既有失败**：`test_success_via_frozen_publisher` 在改动前已失败（日期窗口漂移相关），范围外未改。
4. **source_url 语义**：`/detail?projectId=` 为官方规范可跳转路由（SPA 无 SSR），不可离线解析——按 M5-S1 actionable-fields 口径接受，与方案 §五.1 一致。

---

## 六、合规声明

未运行正式 publish、未修改 `current_run.json`、未覆盖任何现有正式 delivery；未改 Event Schema / Frozen Core / 分类器 / 全局 dedup / Review Layer / 其它来源。已完成，**停止并等待独立审查**。
