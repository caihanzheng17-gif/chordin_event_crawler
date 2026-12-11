# M7_GD_WHLY_APPROVAL_IMPLEMENTATION — 广东省文旅厅官方审批来源最小接入（Task D）

- 日期：2026-12-03
- 来源：广东省文化和旅游厅 审批结果公告（`https://whly.gd.gov.cn/audit_newspjggg/`）
- 域：**广东省级官方地区来源**（重点深圳，同时覆盖广州、佛山、珠海、中山），**非广州专属**
- 状态：最小采集与解析能力已实现并通过定向 + 全量回归；**未发布正式交付，formal 指针未动**
- 性质：官方审批**候选层**，只产出审批候选线索，**绝不生成 Event / 绝不进入推荐**

---

## 1. 新增 / 修改文件

**新增（additive，零既有生产改动）：**
| 文件 | 作用 |
|---|---|
| `sources/gd_whly_approval.py` | 审批公告最小解析 Adapter：索引分页解析 + 详情字段映射 + `ApprovalCandidate` 候选记录（非 Event）|
| `scripts/run_gd_whly_approval.py` | 候选人采集 CLI：离线(fixture) / `--real` 隔离模式，分页跟随 + 逐详情解析 → 隔离 NDJSON + CSV |
| `tests/test_gd_whly_approval.py` | 13 定向用例（分页 / 字段映射 / 城市提取 / 缺失字段诚实 / 重复 / 非演出过滤 / 候选语义边界）|
| `fixtures/gd_whly_approval/` | 真实捕获页固化：`index_page1.html` + `detail_{rakhlin,bbc_wales,shunde}.html` |

**修改：**
| 文件 | 改动 |
|---|---|
| `SOURCE_TRUST_MATRIX.md` | 登记 `gd_whly_approval` 为**官方审批候选层**一行 + 候选语义说明（非第一方 Event 源）|

**零改动**：Frozen Core 7 文件（mtime 2026-09 未变）、`current_run.json`（仍 `20261201-201121-900717`）、M4_S3_RUNS/M4_S3_CURRENT、Task C Tracker（未接入）、既有第一方 Adapter。

---

## 2. 来源入口及分页机制

- **入口**：`https://whly.gd.gov.cn/audit_newspjggg/index.html`（审批结果公告索引）。
- **分页**：20 条/页，可分页 ≥113 页。分页锚点**逐字在真实页面上**（证据驱动，非拼接）：
  - 当前页 `<a class="current" href=".../index.html">1</a>`
  - 下一页 `<a class="next" href=".../index_2.html">下一页</a>`
  - 末页 `<a class="last" href=".../index_113.html">最后一页</a>`
- 采集器沿 `class="next"` 的真实 href 翻页（`--max-pages` 可限定扫描深度；离线为单页 fixture）。
- 索引每条 `<a href=".../content/post_<id>.html">标题</a>`。页面混排 **文物局**（文物保护/考古）与 **营业性演出** 公告；仅标题以 `广东省营业性演出准予许可决定（…）` 开头的判为 `is_performance`（其余保留计数但非演出候选）。

---

## 3. 字段映射和缺失字段情况

`ApprovalCandidate` 字段全部来自详情页真实 label→value（三张真实详情页结构一致）：

| 任务要求字段 | 来源 label / 规则 | 实样（拉赫林） | 缺失处理 |
|---|---|---|---|
| 审批编号 | `证号` | `440303110009` | 无→None |
| 项目名称 | `演出名称` | `拉赫林的疯狂一日` | 无→None |
| 举办单位 | `举办单位` | `深圳交响乐团` | 无→None |
| 举办城市 | `演出场所` 地址前缀 `广东省<市>`（已知城市集匹配） | 深圳（`广东省深圳市…`） | **未知城市→None 不猜** |
| 审批日期 | 权威落款 `广东省文化和旅游厅` 后紧跟的 ISO 日期 | `2026-11-06` | 无→None |
| 原始来源链接 | 索引 `content/post_<id>.html` href（真实，非拼接） | `…/post_4979515.html` | 恒真实 |

**附加保留字段**：`本地演出日期`、`演员人数`、`许可/备案事项`（许可证类型）、`入境停留日期`、`maybe_classical`（标题关键词**信息性提示**，非 music_scope）。

**缺失/上限**（如实）：
- 页面**无** program / ticket_price / ticket_status / 逐场 start_time / 演出者结构化 → 一律不留，**不拼接 URL、不猜曲目**。
- `maybe_classical` 仅按标题关键词（交响/音乐会/独奏/新年音乐会…）作候选分诊 hint，拉赫林（纯人名标题）如实为 False，BBC威尔士新年音乐会/顺德新年音乐会为 True——**绝不作为推荐资格**。

---

## 4. 离线测试结果

- `tests/test_gd_whly_approval.py` → **13 passed**（真实 fixture 驱动）：
  - 索引行数 20 / 演出 11；分页 `page_number=1`、`next=…/index_2.html`、`last=…/index_113.html` 自真实锚点；无重复 post_id。
  - 三详情字段映射（证号/名称/举办单位/城市/日期/审批日期/演员数/事项）全对；城市=深圳/佛山；approval_date 正确。
  - 缺失字段诚实（子集 label → None；未知/非广东城市 → None）。
  - 非演出（文物局）详情 → `parse_detail` 返回 None（不伪造候选）。
  - **边界断言**：模块无 Event/audit/recommend/build_event 依赖（候选层独立，绝不成 Event）。
- **关联**：`test_cpo.py` + `test_gzdjy_adapter.py` + `test_gd_whly_approval.py` → 既有全绿。
- **全量**（repo 根）：**1694 passed / 5 failed / 3 skipped**。5 failed 均**既有/环境**（2 久基线 `test_success_via_frozen_publisher`+`test_ncpa_carries_verified_concert_hall_url`；3 GBK-locale 子进程），不涉新模块。**零新增回归。**

---

## 5. 真实运行结果及候选记录数量

受控 `--real --max-pages 1`（隔离输出 `._m7_gd_whly_real/`，低频，未触碰正式交付）：

```
MODE=REAL   CANDIDATES=11   FAILURES=1
CITY={'深圳': 7, '佛山': 2, '珠海': 1, '中山': 1}
CLASSICAL_HINT=2
```

- **11 条候选**（第 1 页 11 条营业性演出），城市分布**深/佛/珠/中**——实证该源为**广东省级多城市**，非广州专属。
- 唯 1 条 FAIL = `--max-pages 1` 深度上限对 `index_2` 的**诚实终止**（非真实失败）。
- 2 条古典分诊 hint：`BBC威尔士国家交响乐团新年音乐会`(深圳 2027-01-01)、`<寰宇交响，凤城乐章>顺德新年音乐会`(佛山 2026-12-26)。
- **多场次候选身份保留**：`拉赫林的疯狂一日` 出现为 3 条独立审批决定（/第二场//第三场/无后缀，同证号 `440303110009`，同 2027-01-09 深圳）——不同许可决定的同场展示，证号+城市+日期可作后续关联锚。
- 隔离 NDJSON + CSV 写入 `._m7_gd_whly_real/`；离线默认运行（fixture）另产出 `._m7_gd_whly_offline/`（3 候选 + 8 条如实「无详情 fixture」覆盖缺口）。

---

## 6. 与现有第一方来源的关联设计

审批候选**不自动**与第一方 Event 合并（任务边界；M7 跨源匹配只读候选原则不扩展）。

- **候选记录身份锚**：`(city, local_show_date, project_name, organizer, approval_id, source_url)` 已保留，为后续与 **SZYYT / SZSO / SZBO**（及广州 GSO/XINGHAI/GZDJY）做候选→第一方关联预留。
- **语义**：审批 = 官方授权候选线索；第一方来源（具体场次/票态/program）才是**已确认供给**。未来做关联时应：按 city+date+name 把审批候选对齐到第一方 Event，作为「官方存在性佐证」，而非批准即举办。
- **当前**：不自动合并、不写入事件链、不改任何第一方 Adapter。关联为**只读设计预留**，未实施。

---

## 7. 尚存问题及明确后续依赖

1. **审批≠确认举办**：许可决定可变更/取消；`ApprovalCandidate` 恒为候选线索，不能单凭其进入供给。后续依赖「批准→举办确认链」（需与第一方/票务确认对拍）才能提升为可推荐供给（产品立项，不在本任务）。
2. **非全名录**：广东省厅审批为**涉外/涉港澳台**营业性演出，非广东全部门录取；另有广州市局周报（未在本任务接入）为更全但同样涉外。
3. **噪声高**：第一页 11 条中多演唱会/电音（VAC、李健、RaceBace），古典占比 ~2/11；`maybe_classical` 仅标题分诊，无法据此断言内容古典。
4. **多场次候选去重**：同证号多场（拉赫林×3）各自独立审批决定，语义=同一项目不同场次的许可；关联阶段需按演出而非审批行归并。
5. **详情缺失字段**：无 program/ticket/逐场时间结构；`maybe_classical` 不覆盖纯人名标题。
6. **后续推广依赖**：接入其余广东官方审批/周报入口、与第一方源做只读候选关联、与 Task C Tracker 接线（后者**待独立验收**后另行安排，本任务不擅自开始）。
7. **真实全量分页**：本任务只扫第 1 页（低频、受控）；全目录 ≥113 页候选盘点需产品明确低频扫描节奏后才扩。

---

## 边界遵守确认

- ✅ 未改 Frozen Core（7 文件 mtime 未变）/ current_run.json / M4_S3_RUNS / M4_S3_CURRENT；未发布正式交付。
- ✅ 审批候选**绝不**生成 Event / 进入推荐；`ApprovalCandidate` 与事件链完全隔离。
- ✅ 未接入尚待独立验收的 Task C Tracker；未自动合并审批候选与第一方 Event。
- ✅ 未开发与现有第一方来源重复的采集器；最小必要改动，非通用审批平台。
- ✅ 字段全来自真实页面证据；无法提取→缺失，不猜不说、不拼 URL。`maybe_classical` 仅为候选分诊 hint，非 music_scope。
- ✅ 真实运行用隔离输出（`._m7_gd_whly_real/`），未用 fixture 冒充真实结果（离线自用 fixture 仅用于 pytest）。

**完成即暂停，不自行发布，也不擅自开始 Tracker 接线；等待验收。**
