# BJ-SH-S13-A — 产品接入现状审计（只读调查）

- 日期：2026-11-22
- 性质：**全程只读**。未修改任何文件；未安装依赖、未创建目录/文件；未采集/重建/发布；未改 Frozen Core / Event Schema / 推荐链 / M4/M5 逻辑；未用哈希或指纹。
- 结论：**READY_WITH_CONCERNS**

---

## 1. 当前真实产品入口及对应文件

**结论：项目不存在用户侧 App / 前端 / Web UI / API 服务。** `chordin_event_crawler/pyproject.toml` 是**纯库+测试**包（`chordin-event-crawler`），**无 console-script 入口**；`scripts/*.py` 全部为离线、单次、文件式 CLI 交付。全仓 `*.html` 均位于 `_recon_*` / `beijing_recon` / `bjrecon` 等**第三方来源抓取快照**，非 Chordins 自有界面。

**当前唯一的「演出推荐展示/输出」是 CLI 文件产物，入口如下：**

| 入口文件 | 作用 | 输出 |
|---|---|---|
| `scripts/run_m4_s3_recommendations.py` | 生成推荐（M4-S3-S1 冻结） | `m4_s3_recommendations.csv` + `m4_s3_manifest.json`（每次一归档） |
| `scripts/publish_m4_s3_current.py` | 发布稳定「当前推荐」交付 + 指针（M4-S5-S1） | `m4_s5_s1_root_sIVxcE/M4_S3_CURRENT/current_run.json` + 归档副本 |
| `scripts/read_m4_s3_current.py` | 只读消费「当前交付」（M4-S5-S2-S2） | 结构化 JSON（20 字段一致性校验） |
| `scripts/render_m4_s3_current.py` | 只读 Markdown 渲染器（M4-S5-S2 **FROZEN**，S12-E 已按授权实现 S1/S2/S3） | `M4_S5_S2_rendered/<id>/recommendations.md`（"用户看的推荐清单"） |
| `scripts/hint_m4_s3_current.py` / `attach_same_event_hints_m4_s3_current.py` | 同场候选提示（M5-S2-S1/S3，独立文档） | `same_event_hints.md` / `recommendations_with_hints.md` |

> M5-S2-S2 设计文档将冻结渲染器产出的 `recommendations.md` 明确称为**「用户看的推荐清单」**——即当前事实上的"展示层"就是这个 Markdown 文件（有 Web/App 之前）。

---

## 2. 推荐数据的读取和消费链路

```
来源采集 NDJSON ──┬─► run_m4_s3_recommendations.py（判定）──► 归档 manifest+CSV+inputs
                 └─（rebuild_sqlite / sqlite 投影，权威数据源）
发布 publish_m4_s3_current.py ──► M4_S3_CURRENT/current_run.json（稳定"当前"指针）
                                          │
      ┌───────────────┬───────────────────┴───────────────────────┐
      ▼               ▼                                           ▼
 read_m4_s3_current.py   render_m4_s3_current.py               hint / attach
（结构化 JSON 校验）       （Markdown recommendations.md，展示）     （同场候选提示 .md）
```

- **权威只读数据源**：发布归档 `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/<delivery_id>/`（manifest + `m4_s3_recommendations.csv` + 22 列 + `inputs/*.ndjson`）；稳定指针 `M4_S3_CURRENT/current_run.json` 当前指向 `20261122-200653-154955`。
- **消费方**：read / render / hint / attach 四个 CLI + 对应离线测试。**没有任何用户进程/App/服务消费这些数据**。
- **渲染器富字段**（来自归档 obs 的 `event_json`）：`ticket_price / venue_hall / conductor / soloists / source_url` 已在 `recommendations.md` 展示（M4-S5-S2 设计 §7.2）。
- **当前基线无已发布渲染产物**：`M4_S5_S2_rendered/` 下**只有 `20261117-203108-778093`**，尚无当前 `20261122-200653-154955` 的 `recommendations.md`（S12-F 的产物在系统 temp，未落入标准 home）。

---

## 3. 已有用户功能及缺失功能

### 已有（可直接复用/已具备）
- ✅ **近期演出列表生成**：CSV + manifest + Markdown `recommendations.md`（逐条：名称/日期/时间/城市/场馆/演出者/节目摘要/票务状态/来源）。
- ✅ **稳定「当前推荐」交付语义**：`current_run.json` 指针 + 归档（M4-S5-S1 已 REAL 发布验证）。
- ✅ **演出详情信息**（扁平 Markdown 内）：票价、场馆厅别、指挥、独奏者、来源页面链接（来自 `event_json` 富字段）。
- ✅ **S12 展示规则已实装**于渲染器：S1 空字段省略 / S2 票态文案 / S3 已确认同场标记（S12-E + E1 + F 验证通过）。
- ✅ **同场跨来源候选提示**（独立文档，M5-S2）。
- ✅ **来源/购票链接**：`source_url` 在渲染器以「来源页面」展示（北京音乐厅 3 条为真实空 URL，设计空 URL 不伪造）。

### 缺失（真实缺口，需新建/需产品决策）
- ❌ **用户可直接查看列表的入口**：无 Web/App/前端/API；当前只能人工运行 CLI 渲染读取 Markdown 文件。
- ❌ **逐场详情视图/导航**：富字段只在单文件 Markdown 内平铺，无"点进某场看详情"的页面结构。
- ❌ **搜索 / 筛选 / 排序**：无任何用户侧检索/筛选/排序能力（`recommendation_filter` 等为内部判定函数，非用户检索）。
- ❌ **当前基线（20261122）未发布渲染产物**到标准 home：需跑一次渲染器到 `M4_S5_S2_rendered/20261122-...`（纯交付，非能力缺失）。

> 已确认为**刻意延后在范围内的能力**（GSA-01 方向 D、M4-S4-S0 §六/§七）：Web 前端/服务层为最低优先级、依赖方向 A/B；跨来源实体合并须另立项（Frozen identity 源作用域）。

---

## 4. 最小可行产品接入方案

**出发点**：当前已具备一条"从当前归档 → 人类可读推荐清单"的完整只读链路（publish → current → render）。**"让用户能看到推荐"在今天即可实现，无需新建 Web 前端。**

### 建议的最小切片（按价值/成本，各自独立，均复用已有代码，不建 Web 服务）

1. **交付当前基线渲染产物（最小、零新代码）**：对当前交付 `20261122-200653-154955` 运行 `scripts/render_m4_s3_current.py --archive <归档> --out M4_S5_S2_rendered/20261122-200653-154955`，产出正式 `recommendations.md`。→ 这一步就是"用户可查看的推荐清单"的现状交付。**复用冻结渲染器**（已含 S1/S2/S3），纯只读、不发布新推荐、不改归档。
2. **提供结构化只读"当前推荐 JSON"消费者（可选）**：复用 `scripts/read_m4_s3_current.py`（已返回结构化行），作为任何未来 UI/下游的只读数据面；不新增数据层/表/接口框架。
3. **逐场详情（如需）**：富字段已在渲染器读取（price/venue_hall/conductor/soloists/source_url）。若需"详情视图"，可在现有 Markdown 基础上扩展（每场一个详情小节/锚点），仍是**展示层、非新系统**。
4. **明确不做**（本轮范围外，边界明示）：Web/App/前端构建、用户侧搜索/筛选/排序服务化、跨来源实体合并、个性化/排序算法扩展。这些在 GSA-01 方向 D 与 M4-S4-S0 中已判定为低优先级/依赖方向 A/B/需另立项。

---

## 5. 方案涉及的文件和预计修改范围

### 当前直接复用（无需改动）
- `scripts/render_m4_s3_current.py`（S1/S2/S3 已按 S12 实装并验证）
- `scripts/read_m4_s3_current.py`
- `scripts/publish_m4_s3_current.py`、`m4_s5_s1_root_sIVxcE/M4_S3_CURRENT/current_run.json`
- 归档 `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261122-200653-154955/*`

### 涉及文件（若进入实施阶段，均为"展示/交付层"，不碰数据/管线）
- 渲染输出目标：`M4_S5_S2_rendered/20261122-200653-154955/recommendations.md`（新增产物，不覆盖历史 20261117）
- 如需详情视图扩展：仅改 `scripts/render_m4_s3_current.py`（展示层，需单独授权；不默认在本方案内）

### 预计修改范围
- **零数据层改动、零推荐链改动、零 Frozen 改动**。最小切片（第 1 条）**甚至零新代码**（直接调用既有渲染器 CLI）。
- 是否新增薄"发布-渲染"胶水脚本（`publish` → `render` 一步）属实施阶段可选，本审计不实施、不预设。

---

## 6. 尚不确定的事项及其证据

1. **"面向用户"的产品形态未定**：是仅交付 Markdown/CLI 清单（现状最小值），还是要 Web/App 界面？这决定最小接入是"仅渲染交付"还是"需建界面"。
   - 证据：GSA-01 方向 D 标展示层**最低优先级、依赖方向 A/B**；M4-S4-S0 §六/§七明确**不建议在首个切片建 Web 服务**；M5-S2-S2 将 `recommendations.md` 视为"用户看的推荐清单"。
2. **当前基线是否应把渲染产物纳入标准 home 交付**：`M4_S5_S2_rendered/` 现仅 20261117，20261122 尚无正式渲染产物。
   - 证据：S12-F 验证产物在系统 temp（仅验证，未提交标准 home）。
3. **同场跨来源对用户的呈现口径**：S12-C/S12-E 定了"展示层同场标记 + 不合并"，但若未来要"并集去重"/合并需负责人立项。
   - 证据：M4-S4-S0 §四.5、M5 判定：同真实演出跨源为两行独立事件，Frozen identity 源作用域；跨源合并不在消费层擅自做。
4. **搜索/筛选/排序是否产品需要**：当前无任何用户侧检索能力；是否作为后续需求取决于产品定义，非技术阻塞。
   - 证据：全仓无用户侧 search/filter/sort 消费；`filter`/`sort` 命中均为内部判定/候选逻辑。

---

## 7. 结论：**READY_WITH_CONCERNS**

**READY 核**：项目已具备"当前归档 → 人类可读推荐清单"的完整只读链路；**今天即可通过运行既有冻结渲染器为当前基线产出用户可读的 `recommendations.md`（已含 S1/S2/S3 展示规则），无需新建 Web 前端**，不触碰任何数据/管线/Frozen。

**CONCERNS（非阻塞，需知悉/决策）**：
- (a) **无用户侧 App/Web/API 入口**——"产品入口"当前即 CLI+Markdown 文件；是否建设界面是低优先级的既定延后项（GSA-01 方向 D），需产品层面确认接入**形态**。
- (b) **当前基线（20261122）尚无正式渲染产物**落入标准 `M4_S5_S2_rendered/` home——最小接入第一步就是交付它。
- (c) **逐场详情/搜索/筛选/排序缺失**——是否需要在最小接入中包含，取决于产品定义；搜索/筛选/排序服务化亦暂不建议在最小路径做。
- (d) **同场跨来源面向用户的口径**已定为"展示层标记不合并"，任何升级（合并/去重）须另立项。

未出现 BLOCKED：无技术障碍阻止"让用户看到当前推荐"这一最小目标。本审计仅只读调查，不执行任何实现；等待独立审阅后再定最小接入切片。
