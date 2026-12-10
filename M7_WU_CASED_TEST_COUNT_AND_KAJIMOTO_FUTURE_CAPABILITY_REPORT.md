# M7 双任务报告：Wu Case D 测试数字澄清 + KAJIMOTO 远期演出发现能力调查

- 日期：2026-11-27（只读审查 + pytest 收集 + 指标入档修正；**未改动任何功能代码、未执行真实网络采集、未发布**）
- 范围：任务一（测试数字算术澄清，修改仅限报告/记忆中的错误数字表述）；任务二（KAJIMOTO 机制与长期价值评估，纯只读）。

---

## 任务一：Wu Promotion Case D 测试数量澄清

### 1.1 实测（`pytest --collect-only` 于 `chordin_event_crawler/` 内层）

四个 Wu 源测试文件，**无 parametrize、无跨文件重复**，`def test_` 数即 pytest 收集数：

| 文件 | 实测收集 | 类别 |
|---|---|---|
| `tests/test_wu_promotion_adapter.py` | **24** | 既有 adapter |
| `tests/test_wu_gzsz_adapter.py` | **18** | 既有 adapter（广/深） |
| `tests/test_wu_real_tour_matching.py` | **9** | 匹配（M7 tour-matching 修复，2026-11-27 早段会话新增） |
| `tests/test_wu_news_index_discovery.py` | **11** | Case D 新增（/en/news 动态发现） |
| **4 文件合计** | **62** | |

四个文件各自 `--collect-only`：24 / 18 / 9 / 11，合计 **62 tests collected**。

### 1.2 全量对照

- 全量 `pytest --collect-only` = **1517 tests collected**，恰等于 Case D 报告「**1513 passed / 3 skipped / 1 failed**」（1513+3+1=1517）。即 1513 全量数字与收集数完全吻合且内部自洽。
- 唯一 1 failed = 既有已知冻结基准 `test_m4_s4_s2_read_current.py::test_success_via_frozen_publisher`，0 引用 wu，非本批回归。
- Wu 4 文件 62 项全部通过（0 fail / 0 skip）。

### 1.3 62 / 71 / 19 分别是什么、哪些表述错误

- **62**：正确。Wu 4 文件 pytest 实测总数 = 11 + 9 + 24 + 18 = **62**。既有 wu 42 = 24+18 正确。
- **71**：**错误中间和**。报告把「新」写成 12、「匹配」写成 17，于是 12+17+42=71。71 不是任何真实统计，只是两个错误子数的产物。
- **错误子数**：
  - Case D 新增应为 **11**（非 12）——`test_wu_news_index_discovery.py` 实际 11 个测试函数。
  - 匹配应为 **9**（非 17）——`test_wu_real_tour_matching.py` 实际 9 个测试函数。
  - 既有 42 = 正确（24+18）。
- **19**：全量测试增量 1494→1513（早段 tour-matching 会话报告全量 1494，Case D 会话报告 1513）。**12≠11、17≠9 的差**（+1 与 +8）说明 19 不能被简单归因为 Case D 的 Wu-only +11——中间还有并发工作加入的其它测试（仓库存在多会话并发改动，MEMORY.md 明确警告过）。因此：**19 是两次全量运行之间的观察增量，不能等同于 Case D 新增数**。

### 1.4 修正动作（仅报告/记忆数字，未动功能代码）

- 已修正 `memory/m7-wu-news-index-discovery.md`：`12 项全过`→`11 项全过`；结果行 `12新+17匹配+42既有`→`11新+9匹配+42既有`，并注明 71 为错误的中间和。
- 已修正 `memory/MEMORY.md` 索引行：`12新测试`→`11新测试(4文件总62=11+9+24+18)`。
- 未修改任何测试或功能文件。

---

## 任务二：KAJIMOTO 远期演出发现能力调查（只读）

### A. 当前采集机制（代码路径）

- **Discovery 面**：`https://www.kajimotomusic.com/concerts/schedule/`（SSR 单页）→ `sources/kajimoto.py::parse_schedule` 逐 `-cell` 卡片 → `china_entries` 按结构化 `city／venue` 前缀筛中国城市（`CHINA_CITY_SET={上海,北京,香港}`）→ `build_events_from_schedule`。
- **Detail 面**：`/concerts/{slug}/`，`parse_project` 按 `-col` session 块取 DATE/VENUE/PROGRAM/PRICE/BUY TICKET/主催，供 enrichment。
- **运行链**：`scripts/run_kajimoto.py` 复用冻结 `audit_log`/`sqlite_store`；三状态收尾；Discovery 状态如实 `UNKNOWN`（Route A）。
- **传输**：`fetch_schedule`/`fetch_project`（urllib，UA header）。离线 `--offline`（默认，fixture `schedule_full.html`）/ `--real`。
- **主干不含 Detail**：主链只走 Discovery 单页产 Event，Detail 仅供 enrich；单页无分页、无明显空页终止信号。

### B. 30 天窗口在哪里定义、作用于哪层

**结论：30 天窗口只存在于「推荐/资格」层，绝不作用于发现或事件解析层。**

- `pipeline/recommendation_filter.py:44` `WINDOW_DAYS = 30`；第 219 行 `if not (today <= event_date <= today+30): → OUTSIDE_WINDOW`。它只给已存储事件打 `recommendation_status` 标签，**不删除、不排除存储**。
- `kajimoto.py` / `run_kajimoto.py` 中**无任何未来上限**。`today` 仅用于 `_is_past()`——只丢弃**过去**场次，不限制未来多远的场次。
- `build_event`/`validate` 无远期日期上限（`build_event` 解析未来日期合法；`validate` 只校验字段一致性）。

> 换言之：一个「提前数月公布」的中国巡演若出现在 `/concerts/schedule/` 上，会被**立即发现、构建、存储为 Event**，仅在推荐阶段因超出 +30 被标 `OUTSIDE_WINDOW`，待进入窗口自动转为可推荐。**当前链路结构上不会漏掉远期场次。**

### C. 官方页面是否存在其它远期信息入口

- 仅有的**日程面** = `/concerts/schedule/`（SSR 单页、无分页）；detail = `/concerts/{slug}/`。
- `/feed/`（WordPress RSS）为**新闻**非日程（recon 明言）。
- 英文镜像 `/eng/concerts/schedule/` 同日程（英化场馆名），非独立来源。**未发现「艺术家日程」/「未来巡演预告」独立页**（recon & 代码均无）。
- **关键事实**：`schedule_full.html`（2026-11-26 捕获，355 卡片、208 个唯一 project slug）是一个**超大滚动/含历史**的单页——卡片年份覆盖 2019–2027（含大量历史 2019-2022 卡及 2026/2027 未来日本场），但**中国条目仅 5 条，且全部为 2025 年历史场**（RCO Brass 上海 2025-11-23；Schiff 香港×2/北京×2 2025-03）。

### D. 已有证据与仍不确定

**证据（离线 fixture + 真实 run）**：
- 真实采集（RUN `565e3f4e`，`--real`，2026-11-27）：**ok_zero、events_emitted=0、page_errors=0**，run_meta 完整。NDJSON 实证 `run_meta events_emitted:0 outcome:ok_zero`。
- fixture 复现：355 卡 → 5 中国条目全 2025 → `_is_past(today=2026-11-27)` 全丢 → 0 Event。**解析正确**（5 条结构/日期/城市/场馆全部正确读出），非解析缺陷。
- 结论：0 Event = **来源在采集时刻的日程页上没有未来中国场次**（情况 a），**非**采集窗口排除（b）、**非**解析链路无法识别（c）。

**不确定 / 需如实声明**：
- 我未做实时网络访问（任务禁止真实采集），只能以 2026-11-26 fixture + 2026-11-27 真实 run 为证据窗口。**无法排除**：官方在适配器未扫描的其它面（如新闻、艺术家自宣、EN 镜像或日程页之外）另行公布未来中国巡演。当前证据指向：`/concerts/schedule/` 是唯一的中国场次日程面，且捕获时无未来中国场。

### E. 是否需要修改及最小方案

**建议保持现状，不做代码改动。**
- 由于发现/解析层本就没有时间窗口，任何「扩大时间窗口」都**无对象可扩**——来源页面上根本没有未来中国场次可来。扩窗口不会让 0 变非 0。
- 历史 China 卡（2025）被 `_is_past` 丢弃是**正确的诚实行为**，不应放开去产出过期场次。
- 若未来想增强「远期线索发现」，可选（但当前**无证据**表明能产出中国 Event、且受任务护栏「不新增线索存储/调度/审计」约束，故仅列出、不作改动建议）：①同时扫描 EN 镜像以交叉确认；②把 `最靠前的未来中国日期`（若有）纳入发现。二者都不是当前能验证有效的改进，需另行立项并先有真实远期中国场次证据。

### F. 来源优先级与下一步

- **优先级：低（作为独立国源）+ 中（作为高价值互补/corroboration 源）**。KAJIMOTO 单张日程页历史/当前中国卡极少（全量 355 卡中恒为个位数且多为历史），作为独立全量国源**长期收益低**；但其「国际艺术家中国场 + program/票价/票务URL/主催」与场馆源（上海音乐厅/NCPA）同场互证价值高（类 SHOAC↔SPO），是**低风险高价值的补充/去重自检源**。
- **下一步（建议，全部只读/待授权）**：
  - 维持 `run_kajimoto.py` 现状（单页 Discovery + past-gate），把本次 0 视为「来源状态如实结果」而非风险。
  - 若要正式纳入，应与 Anticket/吴氏/其它源一起**联合发布**，且须先有真实未来中国场次数据（当前 0 事件不满足发布条件——与既有 M7 发布阻断一致）。
  - 不建议为远期发现改适配器；只有当未来真实出现「日程页远未来中国卡」或「官方另一处公布远期中国巡演」的证据时，再按需评估新增发现入口（另行立项）。

---

## 边界 / 已遵守约束

- 未改 Event V1.1、Frozen Core、推荐规则、dedup/identity/lifecycle、任何 adapter 功能代码。
- 未执行真实网络采集；仅 `--collect-only`（不执行测试体）收集数量。
- 未访问外部票务平台；未把推断写成已证实事实（详见 D 节不确定项）。
- 修改仅限两处记忆文件中的错误数字/表述（任务一要求「修正报告」）。
- 未新增线索存储/调度/审计；未做无必要 SHA。
