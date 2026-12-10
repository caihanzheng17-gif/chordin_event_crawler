# M6 — NCPA 正式接入方案只读核对

- 日期：2026-11-23
- 性质：**只读核对**。未修改任何代码/配置/测试/fixtures/数据库/正式 Runtime/current_run；未发起网络请求；未重跑采集；未发布；未改 Event Schema 与冻结逻辑；未顺带处理跨源去重。
- 证据：正式链源码（`publish_m4_s3_current.py`、`run_m4_s3_recommendations.py`、`run_m4_s2_read_path.py`、冻结记录）+ 当前交付 `20261122-200653-154955` 输入 + NCPA 隔离 NDJSON（RUN_ID=4825e694）+ **只读临时目录 dry-run**（写入 `/tmp` 临时目录，未触碰项目/指针/正式运行链；非发布）。

---

## 1. 正式 Runtime 如何登记和执行来源？

- **无「来源注册表/白名单」**：`run_m4_s3_recommendations.run()` 与 `publish_m4_s3_current.publish()` 纯以 `inputs = [(ndjson_path, source, evidence_level), ...]` 为入参，来源名是**每次调用传入的字符串参数**，磁盘上无任何登记来源的文件（`grep` 证实 `sqlite_store`/`recommendation_filter`/`run_m4_s3` 无 allowlist/注册表）。
- **执行链**：`publish(inputs, root, today)` → `rm.run()` → `m4s2.inspect_inputs()`（run_id 唯一性门 + 跨源 F-id 表）→ `sqlite_store.rebuild`（共享）→ 读 recommendable → `recommendation_filter.filter_recommendations` → 写 CSV+manifest → 归档 → 原子更新 `current_run.json`。
- **来源接入 = 数据供给**：来源的「接入」本质上就是把该来源的合法 audit NDJSON 作为 input 传入一次 publish。BMH/SMH 正是以 `_____-*.ndjson` 输入加入当前交付的（无代码改动）。

## 2. `run_ncpa_real.py` 与正式主链的实际接口差异

- **无差异/零改造**：`run_ncpa_real.py` 产出的 NDJSON 结构与主链消费完全一致（已实证）：
  - `run_header` 行含 `run_id=4825e694…`、`source=NCPA`、`schema_version=1` → `inspect_inputs` 可读、`rebuild` 可重建；
  - event 行 `event_json` 含链所需的 `event_id/event_date/start_time/city/venue/venue_hall/music_scope/data_status/ticket_status/source_url/ticket_price/program/performers`。
- 主链**不调用任何 adapter/runner**，只读 NDJSON → 无需让主链「认识」`run_ncpa_real` 或 `ncpa.py`。

## 3. 是否可复用现有接入与发布机制，不直接拼接隔离 NDJSON？

- **是，直接复用 `publish_m4_s3_current.publish()` seam**（镜像当前交付的 `publish_driver.py` 模式）。NCPA NDJSON 作为**独立输入文件**加入，与其它来源 NDJSON 同目录由 `rebuild` 统一投影 —— **不存在「手工拼接 JSON」**；投影、去重、过滤全部走共享冻结逻辑。
- **只读 dry-run 实证（临时目录，未发布）**：把 NCPA NDJSON + 当前交付 7 输入一并 `rm.run()`：
  - `rebuild: PASS`；`run_id_conflicts: {}`；`cross_source_fid_groups: 0`
  - 8 runs / 499 观测 / 469 事件 / **68 recommendable**
  - `INCLUDED: 42`（比现 16 增 26）；NCPA 贡献 **29 INCLUDED**
  - CSV 重复 `event_id` 行 = **0**（无 `(source,event_id)` 重复）

## 4. NCPA 接入需修改哪些非冻结文件？

- **运行时代码/配置：零修改**。不需要新建/编辑任何 `.py`、配置、测试、fixtures、来源注册文件。
- 仅需**新生成的数据与发布产物**（非源码）：
  - NCPA 隔离 NDJSON 已存在：`.m6_ncpa_real_run_20261123_212322/audit/NCPA-4825e694….ndjson`；
  - 一次 `publish()` 产生的新 `M4_S3_RUNS/<delivery_id>/` 归档 + 更新的 `M4_S3_CURRENT/current_run.json`（这是发布输出，非代码改动）。
- 唯一可选的**驱动脚本**（仿 `publish_driver.py` 的一次性只读调用器，列出 8 条 input）——与当前交付同款、非业务代码、只调冻结 seam。

## 5. 是否触及 Frozen Core / Event Schema / M4 推荐逻辑 / Renderer？

- **不触及**。冻结范围（据 M4-S4-S1 / M4-S5-S2 冻结记录）含：`publish_m4_s3_current.py`、`read_m4_s3_current.py`、`render_m4_s3_current.py`、`run_m4_s3_recommendations.py`、`recommendation_filter.py`、`sqlite_store.py`、Event Schema、Frozen Core 7/7。
- NCPA 接入只在上述冻结对象**外部**：提供 NDJSON 输入 + 调用既有 `publish()` seam。冻结代码全部 byte-identical 复用。
- `publish()` **不调用 renderer**（renderer 独立 CLI，源码注明不 import/call publish）→ NCPA 接入不改渲染层。

## 6. 接入后如何验证 run_id / source/event_id 唯一性 / 窗口 / 推荐数量？

- **run_id 唯一性**：`m4s2.inspect_inputs` 自动判定，`manifest.run_id_conflicts` 必须为 `{}`。NCPA run_id=`4825e694…` 与现 7 输入（`ca042fbe/f8893688/89e0a5d9/6a33e1cb/d8e546d8/e52edf8d/fee84db6`）全部不同 → 无冲突（dry-run 实证 `{}`；若冲突，`rebuild` 会被置为 `STOPPED_RUN_ID_CONFLICT` 且不发布）。
- **source/event_id 唯一性**：对最终 CSV 校验无重复 `event_id`（dry-run 实证 0 重复）；`cross_source_fid_groups=0` 表示 NCPA 与现有来源无精确 F-id 联动。
- **窗口**：`--today` 显式传 `2026-11-23`（与 NCPA 采集 cutoff 一致，避免回到默认 `local_today` 造成窗位漂移——dry-run 中因 today=11-23，现交付的 11-22 事件转为 OUTSIDE，属预期基线变化，非缺陷）。验收 INCLUDED 全在 [today, today+30]。
- **推荐数量**：`manifest.counts.recommendable_rows` 与 `status_counts`（预期 NCPA +29 INCLUDED），及按 source 的 INCLUDED 分布核对。

## 7. NCPA 与 BMH 是否存在需要处理的同场重叠？

- **当前数据无同场重叠**：NCPA=国家大剧院（歌剧院/戏剧场/音乐厅/小剧场），BMH=北京音乐厅，**场馆不同**。名称比对零命中。
- 仅「中国交响乐团」在两源都出现（NCPA《贝九·九歌》11-26 vs BMH 陈美安音乐会 12-18 / 新年音乐会 12-26）——**是同一乐团的不同场次、不同场馆日期，非同一事件**，无需合并。
- 结论：**无 NCPA↔BMH 同场去重需求**；按边界「不顺带处理跨源去重」，不纳入本次。

---

## 最小接入文件清单、执行顺序、风险、验收标准

### 文件清单（全部仅新增数据/一次性驱动，无源码改动）
1. 输入：`.m6_ncpa_real_run_20261123_212322/audit/NCPA-4825e694….ndjson`（已存在）
2. 一次性驱动（可选，仿 publish_driver.py）：列出 8 条 input（当前 7 + NCPA）
3. 发布产物（publish 自动生成）：新 `M4_S3_RUNS/<ts>/…` + `M4_S3_CURRENT/current_run.json`

### 执行顺序
1. 核对 8 条输入 NDJSON 均存在、run_id 互异；
2. 隔离根 `publish()` dry-run（`root=<临时隔离根>`，`today=2026-11-23`）确认 `rebuild=PASS`、无 run_id conflict、CSV 生成；
3. 核对 dry-run CSV：NCPA 29 INCLUDED、`event_id` 无重复、窗口正确、`source_url` 29/29 真实；
4. 正式 `publish()`（按授权另行执行）→ 保全旧指针/归档，成功才原子更新指针；
5. 只读复核新 `current_run.json` + manifest。

### 风险点
- **窗口基线**：today 与 NCPA cutoff 不一致会导致 INCLUDED/OUTSIDE 统计偏差（须显式 today=2026-11-23）。
- **票务弱项**：NCPA 全 ticket UNKNOWN → 新交付 `on_sale_subset_count` 不增（dry-run 5），NCPA 行均「票务未知」；这是已知源限制，非缺陷，需在验收里如实标注。
- **单发布者约束**：publish 须串行、不可与其它发布并发（既有冻结约束）。
- **交付归档不可逆**：新 delivery_id 生成后即为历史归档，一经发布不覆盖。

### 验收标准
| 项 | 判定 |
|---|---|
| `manifest.rebuild == "PASS"` | 必须 |
| `run_id_conflicts == {}` | 必须 |
| `cross_source_fid_groups == 0` | 必须 |
| 新交付 CSV 出现 source=NCPA 的 INCLUDED 行 | 必须（预期 29） |
| 最终 CSV 无重复 `event_id` | 必须 |
| NCPA INCLUDED 全在 [today, today+30] | 必须 |
| NCPA `source_url` 29/29 非空 | 必须 |
| 冻结文件均未改动（byte-identical） | 必须 |

---

## 结论

**可以进入一次受控的 NCPA 正式接入实施。**

- 接入是全数据供给、零代码改动；完全复用既有冻结 `publish()` seam，不触碰 Frozen Core / Event Schema / M4 推荐逻辑 / Renderer。
- 只读 dry-run 已实证：NCPA NDJSON 与现交付 8 源合并 `rebuild PASS`、无 run_id 冲突、0 重复 event_id、NCPA 贡献 29 条 INCLUDED（北京 INCLUDED 3→31），且 NCPA 自带真实 `source_url`。
- 唯一需在实施中守住的：显式 `today=2026-11-23` 与窗口一致；接受 NCPA 票务 UNKNOWN（票务弱项，如实标注）；遵守单发布者串行。按「一次受控实施 + 只读复核」执行即可，无需先改任何代码。

**边界声明**：本轮仅只读核对 + 临时目录 dry-run；未发布、未改 current_run、未改任何冻结/业务文件。已完成并停止，等待审查。
