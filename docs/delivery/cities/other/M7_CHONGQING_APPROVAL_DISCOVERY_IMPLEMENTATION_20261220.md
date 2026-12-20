# M7-NCW 收尾批次 B — 重庆官方演出审批 Discovery 层实现（DISCOVERY_ONLY）

- **Date**: 2026-12-20（北京时间）
- **任务**: M7 收尾批次 **工作线 B** —— 重庆官方演出审批（`whlyw.cq.gov.cn`）Discovery 实现
- **性质**: **Discovery 层实现**（非正式发布；不产 Event、不进 M4、不切指针、不影响推荐）
- **最终状态**: **IMPLEMENTED（Discovery_Only）** — commit `592791f`

---

## 〇、一句话结论

按阶段2-4 重庆审批调查（`M7_WUHAN_CHONGQING_OFFICIAL_APPROVAL_SURVEY_20261220.md`）的 **DISCOVERY_ONLY** 结论实现：重庆市文旅委「文化/行政许可结果」周更 SSR 表格（404 条、~2023-07~2026-12、27 页分页）→ `chordins_core/sources/cq_whly_approval.py` 解析为 **ApprovalCandidate 候选线索**。**绝不产 Event / 绝不进推荐 / 绝不造钟点**——因页面只有日期区间/单日、无开演钟点，结构上不可能产推荐 Event。

## 一、授权与边界

Owner（收尾批次授权）授权：实施、隔离验证、Git 提交 push。本工作线为 **Discovery 层**，非正式发布——不产 Event、不进 M4、不切 `current_run` 指针、不改 Frozen Core / 全局分类 / 票态规则。**关键诚实边界（严格遵守）**：
- **不能将审批日期区间当成逐场演出日期**；`演出时间` 仅日期区间/单日语义。
- **不能自行补造 start_time**（页面开演钟点 0 命中）。
- ApprovalCandidate `maybe_classical` 只是线索提示，**绝非 music_scope**，绝不喂推荐逻辑。

## 二、真实来源结构（证据）

| 项 | 值 |
|---|---|
| 入口 | `whlyw.cq.gov.cn/zwgk_221/fdzdgknr/xzxk/xzxkjg/whxzxkjg/` |
| 索引 | 「文化/行政许可结果」分页列，`createPage(27, _nCurrIndex, "index", "html")` 数据，`index.html`+`index_N.html` |
| 批次 | 标题编码类别：`2026年12月行政许可事项（演出）（11.27-12.3）` vs 演出机构/网文/艺术品 |
| 演出批次表头 | `序号\|许可编号\|许可对象\|许可事项\|演出地址\|演出时间\|许可日期\|许可机关` |
| 演出时间 | **仅日期区间/单日**（`2026/12/19 至 2026/12/20`、`2027/3/20`）——**无开演钟点**（全文正则 `\d{1,2}[:：]\d{2}`/`开演`/`\d+时\d+分` 均 0 命中） |

证据（真实采集，git 未跟踪 `_phase2_approval/evidence/`，fixtures 副本已入库）：`cq_index.html`、`cq_index_26.html`（末页）、`cq_202612_batch.html`（12-08 演出批次 12 条）、`cq_202611_batch.html`（11-24 演出批次 10 条）。

## 三、实现

- **`chordins_core/sources/cq_whly_approval.py`**：
  - `parse_index` → 批次条目 + `total_records=404` / `total_pages=27` / `current_page`（1-based）+ `next_page_url`（仅当存在明确 page count 时才构造 `index_{N+1}.html`，不猜）。
  - 只保留 `行政许可事项（演出）` 批次（排除演出机构/网文/艺术品 10 条/页）。
  - `parse_batch` → 从批次正文找到表头==规定列的 `<table>`，每数据行一条 `ApprovalCandidate`。
  - 字段全来源于真实表格单元格；`approval_date` 斜杠→ISO；`演出时间` 原样保留（日期区间/单日）。
- **`scripts/run_cq_whly_approval.py`**：离线（fixtures）/ real 两模式；分页推进；产物 NDJSON+CSV；只写 `--out`，绝不写 `M4_S3_RUNS/CURRENT/指针`；缺详情 fixture 的批次如实 `FAIL`，绝不伪造候选。
- **fixtures**：副本自真实采集证据（2 索引页 + 2 演出批次详情）。
- **`tests/test_cq_whly_approval.py`**（10 项）。

## 四、验证结果

- **索引**：404 条 / 27 页 / 第 1 页 next=`index_2.html`；末页 next=None ✅
- **（演出）过滤**：15 条/页中 5 演出、10 非演出（机构/网文/艺术品），全不误标 ✅
- **12-08 批次** 12 条逐行解析正确（许可编号/对象/事项/地址/时间/日期/机关）✅
- **国泰独立增量**（相对 cqdjy）识别：**德国杜塞尔多夫青年交响** 2027/1/2、**维也纳之声2027** 2027/1/8，`maybe_classical=True` ✅
- **诚实边界**：`ApprovalCandidate` 无 `start_time`/`event_date` 字段；无任一候选钟点；`maybe_classical≠music_scope`；**不产 Event**（无 `build_event`/`build_all` 出口）✅
- **Runner 离线**：`CANDIDATES=22`（12-08:12 + 11-24:10）、`CLASSICAL_HINT=8`、国泰醒目、缺 fixture 批次如实 FAIL、无 `M4_S3_CURRENT`/`DELIVERY` ✅
- **全量测试**：**2236 passed / 3 skipped**（+10 本轮；3 skip 环境 symlink 权限，与本次无关）
- **Git**：`592791f` 已提交；`git diff --check` 通过；显式 `git add` 8 个本任务文件（不含其他 Agent 文件）

## 五、为何不产 Event / 不进 M4

审批≠可售排期（可变更/取消）；页面**无开演钟点、无逐场/多场、无节目单/票价/票态**结构 → 结构上不可能产推荐 Event。本层定位 = **窗内古典候选预警线索**（Discovery/ProjectLead 语义），供后续与第一方逐场源（cqdjy 等）对照或人工处置，绝不自动并入推荐。

## 六、未完成 / 交由 Owner

- 重庆城市场馆归一（国泰艺术中心/重庆大剧院/永川体育馆等）与审批候选→第一方 Event 的关联核对：本层仅保留 `venue_address` 原样，关联责任留给人工/后续。
- Work Line A2（温州高新独立调查）、C（吴氏历史覆盖矩阵）、D（宁波完整重调查）、E（既有/未发布来源纠偏）、F（最终收口）按收尾批次既定顺序推进。
