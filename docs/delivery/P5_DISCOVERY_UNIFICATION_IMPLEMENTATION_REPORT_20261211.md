# P5 — Discovery 统一与香港全国覆盖实施报告

- 日期：2026-12-11
- 设计依据：[历史架构实施方案](../architecture/ARCHITECTURE_IMPLEMENTATION_PLAN_20261211.md) v3 第 P5 章（§5.1–5.6）+ 任务授权书
- 前置：P1/P2/P3/P4 已验收并推送；开工基线 `822a4a5`（与 origin/master 同步，0/0）
- 范围：仅 P5 Discovery 统一；**不**重新审计全国来源、**不**重做香港盘点、**不**新增爬虫、**不**扩展 Event/M4
- 工程规范：遵循 `docs/architecture/CHORDINS_ENGINEERING_AND_REPO_CHARTER.md`
- **修订记录**：本修订（已提交 `7d95828` 后，DP 实施 P5 Coverage 观察窗口语义修正）——
  去除全局 `round_count` 作为覆盖证据的做法，改为由真实 `observation_window_id` 证据
  分别按 source / city / kind 独立派生；`negate()` 改为保留撤销状态与窗口历史；
  真实样本据实按**单一观察窗口**报告，不再宣称未经两轮真实证据支撑的 `coverage_evidenced`。

---

## 一、目标与三概念严格分离

P5 建立轻量、统一的 Discovery Capability Registry / Discovery Result 归一化 / Coverage Status 派生，让全国来源与城市来源（含香港）使用统一的发现语义。核心红线（v3 §5.1）：

> **Source Capability ≠ Discovery Result ≠ Coverage Status**
> Capability（理论上能发现什么）只来自登记，**绝不**单独产生 Coverage；Coverage 只能由**真实 Discovery Result** 派生。

| 概念 | 含义 | 产生方式 | 是否覆盖证据 |
|---|---|---|---|
| Source Capability | 来源*理论上*能发现什么 | Registry 只读登记（源于 `SOURCE_TRUST_MATRIX.md` + 真实 Adapter） | ❌ |
| Discovery Result | 来源*实际*发现了什么 | 真实 Adapter 输出的归一化 `DiscoveryRecord` | ✅（唯一证据） |
| Coverage Status | 某城市/项目是否已有真实发现证据 | 由 DiscoveryResult 集合只读派生 | 派生结果 |

## 二、实际模块：`chordins_core/sources/registry.py`

只读 + 轻量内存累积；**未新增持久化数据库**（v3 §5.2 "除非证明必要，不新建持久化历史"；跨轮累积用内存 collector 承载）。

### 数据结构

- **`SourceCapability`**（frozen）：`source` / `name` / `category` / `cities` / `can_discover_hong_kong` / `discovery_kinds` / `run_frequency` / `basis`。只读常量，**不复制**信任评级、不自证覆盖。
- **`DiscoveryRecord`**（frozen）：统一发现结果 `source / kind(project|concrete_stop) / city / date_range / source_url / discovery_identity / version`。稳定累积键 = `(source, discovery_identity, kind, city)`（v3 §5.4）；显示识别非法 kind。
- **`DiscoveryResultCollector`**：以稳定键 `(source, discovery_identity, kind, city)` 累积，**为每个稳定键记录其实际出现过的不同 `observation_window_id` 集合**（同窗重复添加不重复计数、不同窗可区分）；`first_seen`/`last_seen` 仅作元数据，**不作为窗口数量**。另以 `mark_source_run(source, window_id, ok)` 记录来源运行结果（ok/failed），用于区分**未运行 / 成功空运行 / 失败运行**。仍为内存结构，不落盘。
- **`CoverageStatus`**（只读派生，构造传入 registry + collector，**无全局轮数**）：`city()` / `source()` / `for_kind()` / `hong_kong()` / `summarize()`。窗口数由各维度**有效（未撤销）记录**的真实窗口并集派生，分别独立统计，不互借。
- **`default_registry()`**：5 个真实来源的能力登记（见 §四）。

### 观察窗口与运行结果语义（修正后）

- **`observation_window_id`**：每次真实来源观察运行必须携带显式窗口身份；同一次运行内的重复调用 / 重试 / 多 Adapter 输入复用同一 ID；不同独立运行用不同 ID。**不用**调用次数、时间戳变化或任何全局轮数代替。
- 来源**未运行**：无该来源观察记录；**成功运行但无发现**：保留 `ok` 运行记录但**不**构成发现窗口证据；**运行失败**：记 `failed`，**不**当作成功的空观察。
- **同窗口重复调用**：不增加窗口数量。

### Coverage 等级（`_COV_*` 常量，按维度独立派生）

| 等级 | 触发条件 | 说明 |
|---|---|---|
| `no_evidence` | 该维度无有效发现记录 | 即使来源能力表里有该城市，也**不**显示已覆盖 |
| `discovery_observed` | ≥1 有效记录，但真实有效发现窗口 < 2 | 单窗观察，不宣称稳定覆盖 |
| `coverage_evidenced` | 该维度在 ≥2 个**不同真实观察窗口**均有有效发现 | 由真实窗口证据支撑才能达到 |

### 归一化映射（v3 §5.2）

读取各真实 Adapter 已文档化字段，把真实输出映射为统一 `DiscoveryRecord`（不做抓取、不发明字段）：

| 映射函数 | 输入（真实 Adapter 输出） | 输出 |
|---|---|---|
| `map_wu_projects` | P1 `ProjectLead`（`discover_project_feed`） | 每城一条 `project` 记录（`discovery_identity=key`） |
| `map_njsjy_project` | `njsjy.Project` | `project` / 南京，identity=`project_id` |
| `map_kajimoto_session` | `kajimoto.ScheduleEntry` | `concrete_stop`，城市取自 entry.city（含香港），identity=`detail_url` |
| `map_hkphil_stop` | `hkphil.ConcertCard` + `Session` | `concrete_stop` / 香港，identity=`slug#date` |
| `map_tjyy8_session` | `tjyy8.Detail` + `Session` | `concrete_stop` / 天津，identity=`detail_id#date` |

## 三、与 P4 的衔接边界（P4 归属规则不被绕过）

P5 **不**自动产生 `project_ownership` 归属 Claim、**不**把 Discovery Result 当归属证据、**不**自动创建正式 `project_event_links`、**不**创建 Event。`DiscoveryResultCollector`/`Registry` 无任何归属/正式关联创建能力；DiscoveryRecord 是可追溯的发现记录（kind 显式 project / concrete_stop），而非归属 Claim 或 Event。

## 四、Registry 能力登记（5 个真实来源，源于 SOURCE_TRUST_MATRIX + 各 Adapter）

| source | 名称 | 级别 | 可发现城市 | 香港能力 | discovery_kinds | 频率/依据 |
|---|---|---|---|---|---|---|
| `wu` | Wu Promotion | 全国 | 沪/京/穗/深/西/宁 | ❌ | project + concrete_stop | weekly；wu_promotion.py + P1 |
| `kajimoto` | KAJIMOTO | 全国 | 沪/京（能力含香港） | ✅ | project + concrete_stop | weekly；kajimoto.py `CHINA_CITY_SET` 含香港 |
| `tjyy8` | 天津演艺网 | 城市 | 天津 | ❌ | concrete_stop | offline/real (R1-E)；tjyy8.py |
| `njsjy` | 江苏大剧院 | 城市 | 南京 | ❌ | project（仅项目级） | offline/real；njsjy.py |
| `hkphil` | 香港管弦乐团 | 城市 | 香港 | ✅ | concrete_stop | weekly；hkphil.py |

## 五、真实样本验证（5 来源，真实单一观察窗口）

用**真实 fixture + 真实 Adapter** 输出验证（`kajimoto`/`wu`/`njsjy`/`hkphil`/`tjyy8`），统一记入单一真实观察窗口 `2026-12-11-real-snapshot`。

| 来源 | 真实输入 | 归一化产出 | 覆盖（单一真实窗口） |
|---|---|---|---|
| `njsjy` | `newOperasDetail.json` → `njsjy.discover()` | 37 条真实 project | 南京 `discovery_observed`（窗=1） |
| `hkphil` | `concert_list_sc.html` → `parse_concert_list()` | 83 条真实 HK 场次 | 香港 `discovery_observed`（窗=1） |
| `kajimoto` | `schedule.html` → `parse_schedule()` | 3 条中国场次（上海/北京；本 fixture 无香港场次） | 上海/北京 `discovery_observed`（窗=1） |
| `tjyy8` | `detail_10767.html` → `parse_detail()` | `concrete_stop` 天津（全套勃拉姆斯交响曲） | 天津 `discovery_observed`（窗=1） |
| `wu` | 无真实 fixture 快照（真实 project feed 属 P1 运行时） | — | 仅能力登记 `no_evidence`（如实） |

**关键结论（香港全国覆盖，真实证据优先 v3 §5.5）：**

- `reg.sources_for_city("香港")` 列出 `kajimoto`（能力）与 `hkphil`（真实源）——但**只有真实发现**才产生覆盖证据。
- 本样本香港覆盖的唯一贡献来源是 `hkphil`（83 条真实场次）；`kajimoto` 虽有香港能力登记，但因本 fixture 无真实香港场次，**未**产生香港覆盖证据。这正是 P5 要证明的分离：kajimoto 能"登记香港能力"却不"伪造香港覆盖"。

### 证据限制声明（如实降低等级）

本仓库 fixture 为**单一历史快照**，未提供同一发现内容的**两个独立观察窗口**快照。按任务要求
"不得将同一批历史样本复制到两个窗口 ID 后宣称完成两轮真实观察"，本报告**刻意不**把上面任一来源
标注为 `coverage_evidenced`：凡有真实发现的来源均**如实**报告为 `discovery_observed`（真实窗口数=1）。
`coverage_evidenced`（两窗）仅在单测中以**真实不同窗口 ID** 触发展示（见 §六），不作为真实运行的
覆盖结论。待未来有两次独立真实发现运行后，方可据实升级对应等级。

## 六、测试

- 新增/修订 `tests/test_discovery_registry_p5.py`，**17 项验收行为全过**：
  - 原行为：①Capability≠Coverage ②kind 区分 ③多城市发现 ④香港发现（单窗 observed/两窗 evidenced）⑤全国/城市统一映射 ⑥identity+version（窗口不作为轮数）⑧无结果→无覆盖 ⑨Project Lead 不当场次 ⑩P4 归属不被绕过 ⑪Event/M4/Frozen Core 隔离。
  - **新增观察窗口语义专项**：`test_same_window_repeat_not_two_rounds`（同窗重复不达 evidenced）、`test_coverage_requires_two_distinct_windows`（两窗才 evidenced）、`test_source_missing_round_not_promoted`（来源缺轮不因他源提升）、`test_source_empty_run_distinguished_from_not_run`（区分未运行/成功空运行）、`test_failed_run_not_counted_as_empty_observation`（失败不冒充空观察）、`test_negate_drops_window_tally`（撤销后按剩余有效证据重派生）。
- 全量回归：**1932 passed, 3 skipped**（基线 1915 → P5 首次 1926 → 本次 +17 修订后 1932；3 skip 为预存在 Windows 符号链接权限 skip）。
- Frozen Core 7 文件 + P1–P4 + `sqlite_store` / `recommend` / `recommendation_filter` / M4 / 正式 DB / 正式指针：**零变更**。

## 七、责任边界与未做之事

- 未重新审计全国来源、未重做香港盘点、未新增爬虫、未扩展 Event/M4。
- 未新增持久化历史（§5.4 跨轮累积用内存 collector，未证明需要落盘）。
- 未接管 P4 归属判定；只做发现统一语义。
- 未修改 P1–P4 / Frozen Core；Git 提交仅含 `chordins_core/sources/registry.py`、`tests/test_discovery_registry_p5.py`、本报告、（及若必要的 `docs/README.md`）。

## 八、交付物清单

- 新模块：`chordins_core/sources/registry.py`（观察窗口语义修正）
- 新测试：`tests/test_discovery_registry_p5.py`（17 passed）
- 本报告：`docs/verification/P5_DISCOVERY_UNIFICATION_IMPLEMENTATION_REPORT_20261211.md`
- 索引更新：`docs/README.md`

---

*停止，等待 Owner Final Review。*

