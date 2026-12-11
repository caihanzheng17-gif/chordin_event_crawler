# P5 — Discovery 统一与香港全国覆盖实施报告

- 日期：2026-12-11
- 设计依据：`ARCHITECTURE_IMPLEMENTATION_PLAN_20261211.md` v3 第 P5 章（§5.1–5.6）+ 任务授权书
- 前置：P1/P2/P3/P4 已验收并推送；开工基线 `822a4a5`（与 origin/master 同步，0/0）
- 范围：仅 P5 Discovery 统一；**不**重新审计全国来源、**不**重做香港盘点、**不**新增爬虫、**不**扩展 Event/M4
- 工程规范：遵循 `docs/architecture/CHORDINS_ENGINEERING_AND_REPO_CHARTER.md`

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
- **`DiscoveryResultCollector`**：以稳定键跨轮累积，首见记 `first_seen`、再次观察刷新 `last_seen`；同一稳定对象 + 版本不重复；版本变化更新 `date_range`；`negate()` 用反证撤销一条证据（衔接 P2 撤回语义）。
- **`CoverageStatus`**（只读派生，构造时传入 registry + collector + `round_count`）：提供 `city()` / `source()` / `for_kind()` / `hong_kong()` / `summarize()`。
- **`default_registry()`**：5 个真实来源的能力登记（见 §四）。

### Coverage 等级（`_COV_*` 常量）

| 等级 | 触发条件 | 说明 |
|---|---|---|
| `no_evidence` | 仅有能力登记 / 无真实发现 | 即使来源能力表里有该城市，也**不**显示已覆盖 |
| `discovery_observed` | ≥1 真实发现，但仅 1 个观察窗 | 标注"基于单轮观察窗"，不宣称稳定覆盖 |
| `coverage_evidenced` | ≥2 观察窗累积仍有真实记录 | 可持续覆盖；单轮缺失**不**取消（跨轮累积） |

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

## 五、真实样本验证（5 来源 × 两轮，香港全国覆盖）

用**真实 fixture + 真实 Adapter** 输出验证（`kajimoto`/`wu`/`njsjy`/`hkphil`/`tjyy8`）：

| 来源 | 真实输入 | 归一化产出 | 城市覆盖（2 轮） |
|---|---|---|---|
| `njsjy` | `newOperasDetail.json` → `njsjy.discover()` | 37 条真实 project | 南京 `coverage_evidenced` |
| `hkphil` | `concert_list_sc.html` → `parse_concert_list()` | 83 条真实 HK 场次 | 香港 `coverage_evidenced` |
| `kajimoto` | `schedule.html` → `parse_schedule()` | 3 条中国场次（上海/北京；本 fixture 无香港场次） | 上海/北京（项目/场次）；本 fixture 未形成香港证据 |
| `tjyy8` | `detail_10767.html` → `parse_detail()` | `concrete_stop` 天津（全套勃拉姆斯交响曲） | 天津（映射正确性验证） |
| `wu` | P1 `ProjectLead` 隔离字段 | project 多城展开 | 北京/广州 多城 project 证据 |

**关键结论（香港全国覆盖，真实证据优先 v3 §5.5）：**

- `reg.sources_for_city("香港")` 列出 `kajimoto`（能力）与 `hkphil`（真实源）——但**只有真实发现**才产生覆盖证据。
- 本样本中香港覆盖 `coverage_evidenced` 的**唯一贡献来源是 `hkphil`**（83 条真实场次，2 轮累积）；`kajimoto` 虽有香港能力登记，但因本 fixture 无真实香港场次，**未**产生香港覆盖证据。
- 单轮真实发现 → `discovery_observed`（不宣称稳定）；两轮累积 → `coverage_evidenced`；单轮缺失不取消覆盖。

这正是 P5 要证明的分离：kajimoto 能"登记香港能力"却不"伪造香港覆盖"。

## 六、测试

- 新增 `tests/test_discovery_registry_p5.py`，**11 项验收行为全过**：①Capability≠Coverage ②kind 区分 ③多城市发现 ④香港发现 ⑤全国/城市统一映射 ⑥identity+version ⑦Coverage 派生规则（单轮 observed/多轮 evidenced/缺轮不取消）⑧无结果→无覆盖 ⑨Project Lead 不当场次 ⑩P4 归属不被绕过 ⑪Event/M4/Frozen Core 隔离。
- 全量回归：**1926 passed, 3 skipped**（基线 1915；+11 全为 P5；3 skip 为预存在 Windows 符号链接权限 skip）。
- Frozen Core 7 文件 + `sqlite_store` / `recommend` / `recommendation_filter` / M4 / 正式 DB / P4 关联：**零变更**。

## 七、责任边界与未做之事

- 未重新审计全国来源、未重做香港盘点、未新增爬虫、未扩展 Event/M4。
- 未新增持久化历史（§5.4 跨轮累积用内存 collector，未证明需要落盘）。
- 未接管 P4 归属判定；只做发现统一语义。

## 八、交付物清单

- 新模块：`chordins_core/sources/registry.py`
- 新测试：`tests/test_discovery_registry_p5.py`（11 passed）
- 本报告：`docs/verification/P5_DISCOVERY_UNIFICATION_IMPLEMENTATION_REPORT_20261211.md`
- 索引更新：`docs/README.md`

---

*停止，等待 Owner Review。*
