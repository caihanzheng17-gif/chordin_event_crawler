# M5-S1-S0 — 可行动字段设计确认（Actionable Fields Design Confirmation）

**任务性质：** 只读设计确认，不实施代码修改
**设计日期：** 2026-11-21
**工程根（规范绝对路径）：** `<HOME>\Documents\Chordins\chordin_event_crawler`
**依据：** M5-S0 只读审查（2026-11-20，结论 `READY_WITH_CONCERNS`）P0 方向 + 磁盘真实数据（`.m4_s3_s4_joint_validation_20261117/` 五份真实 NDJSON + manifest + 32 行推荐 CSV）+ 工程只读代码核对（Event Schema、四来源适配器、M4-S3 推荐筛选、M4-S4 发布/消费、M4-S5-S2 渲染）。
**交付物：** 本报告（唯一新增文件）。

> **只读承诺（对照任务书 §2 / §5）：** 本报告未修改任何代码 / 测试 / 配置 / 冻结记录 / Event Schema / Frozen Core 7/7 / M4-S3 / M4-S4-S2 / M4-S5-S2 冻结对象 / Notion；未启动 Runtime、未采集、未增 SHA / 哈希 / 行数 / 字节数等记录；仅以磁盘真实产物与代码证据为依据，不推测字段含义。本阶段**只交付设计说明，不实施**。

---

## 0. 结论（三选一）

**`READY_WITH_CONCERNS`**

理由：
- **字段本身已 100% 在库可恢复**（`event_json` 持有 `source_url / ticket_price / venue_hall`，后两者经 M4-S5-S2 只读渲染层已实证可在展示端还原并正确收紧显示语义）。
- **结构化输出（推荐 CSV / 消费 JSON）当前 19 列不含这三个字段**，是本次设计唯一要解决的真实缺口（M5-S0 G-ASR）。
- **最小方案 = opt-in 扩列投影**（纯加列、不改判定 / 窗口 / 票务语义 / Event Schema / 冻结消费者 / 冻结渲染器），改动面收敛到单一运行脚本的投影处。
- **CONCERN（需要负责人授权，非阻塞）**：扩列发生在 `run_m4_s3_recommendations.py`（M4-S3 接受链路末端），虽**不在 M4-S4-S2-S2 冻结范围**（该冻结记录 §七 明示 `run_m4_s3_recommendations.py` 不在冻结对象内），但 M5-S0 P0 / §8 P0 已把「扩列」明确定性为**需负责人明确授权「仅扩列、不改判定/窗口/验证语义」**的边界变更。本文不自行实施扩列，等待授权。
- 若不获授权，现有 M4-S5-S2 渲染层已提供完整的可行动字段展示路径（读归档 NDJSON 还原），可作为不触碰任何冻结/Core 的降级交付。

---

## 1. 当前字段语义与数据覆盖（逐字段实证）

以下每字段：**存储位置**、**实际语义**、**四来源有效数据量**、**UNKNOWN/空值/不可靠情况**、**能否直进 CSV/下游**。覆盖量为磁盘真实五份 NDJSON 只读解析（`event_json` 层），与 M5-S0 §3 一致。

### 1.1 `source_url` —— ⚠️ 重点：不得默认解释为购票链接

- **存储：** 唯一权威处 = 权威 NDJSON 观测的 `event_json.source_url`（Event Schema 字段）；当前**未投影进推荐 CSV**。
- **真实语义（按来源，均已无码核实）——四来源各不相同：**
  | 来源 | source_url 形态（真实样本） | 指向什么页面 | 是否购票链接 |
  |---|---|---|---|
  | SZYYT | `https://www.szyyt.com/performance/show_*.html` | **官方详情页** | ❌ 否 |
  | SZSO | `http://www.sso.org.cn/infodetail.action?id=…&pid=305` | **详情页**（`DETAIL_PATH`） | ❌ 否 |
  | SZBO | `http://www.szbo.com.cn/piao/4/<ticketId>.html` | **票务通平台 `/piao/` 演出/票档落地页**（承载购票动作的演出页） | ⚠️ 最接近购票入口，但仍是演出落地页，非直接支付链接 |
  | 乐游 | `https://www.meet-in-shanghai.net/cn/…` | **发现/详情页** | ❌ 否 |
- **覆盖：** szyyt 58/58、szso 13/13、szbo 9/9、乐游 330/330（≈100%）。
- **不可靠/空值：** 无空值；但**语义必须按来源区分**（SZYYT/SZSO/乐游 = 详情页，SZBO = 票档落地页）。
- **能否直进 CSV：** 可，纯投影。**但输出字段名、标签必须区分「详情链接」与「购票链接」，不得把详情 URL 冒充购票链接。**
- **独立购票链接字段：缺失（如实标记）。** Event Schema V1.1 无 `buy_url` 字段（`sources/szyyt.py` 模块 docstring 明示：*"The Event schema has no ``buy_url`` field, so the adapter keeps the official detail page in ``source_url``"*）。SZYYT 适配器虽在解析层识别到页内购票按钮 `buy_url`，但**只保留在诊断用 `ParsedShow.buy_url` 上，未持久化进 Event**；SZSO/SZBO/乐游无独立购票 URL。→ **本项目当前数据无「独立购票链接」，不得用 `source_url` 冒充。**

### 1.2 `ticket_price` —— 保留真实值及未知状态

- **存储：** `event_json.ticket_price`（Event Schema，字符串，`models/event.py` `# kept as string, never numeric`）；当前**未投影进 CSV**。
- **语义：** 面价串。SZYYT/SZBO 为真实面价；SZSO/乐游源端无票价。
- **覆盖（真实）：** szyyt 58/58、szbo 9/9、szso **0/13**、乐游 **0/330**（合集 39/382 ≈ 10%）。
- **不可靠/空值：** 缺失即为「未知」，必须保留未知状态（**不得把 UNKNOWN 伪装成免费**）。SZBO 的 `50.01` 等为真实优惠面价，非免费。
- **能否直进 CSV：** 可，纯投影；稀疏在展示端如实标注「票价未提供」。

### 1.3 `ticket_status` —— 已在 CSV，保留现有语义，不承诺实时库存

- **存储：** **已在推荐 CSV 19 列**（`ticket_status`）+ `ticket_label` / `ticket_saleable` 派生列。
- **覆盖/分布（真实 32 行 & 事件层）：**
  - `event_json` 层：szyyt 58×UNKNOWN、szso 13×UNKNOWN、szbo 9×ON_SALE、乐游 330×UNKNOWN。
  - 推荐行：32 行中 UNKNOWN 30 / ON_SALE 2（`on_sale=2`，均为 SZBO INCLUDED）。
- **语义（冻结，M4-S3-S1）：** `ON_SALE` =「来源报告可售」，**不是**实时库存保证（消费端已收紧：仅 `ON_SALE` 显示「来源报告可售」，其余一律「票务未知」）。
- **结论：** 已可直进下游；**无需改动**。保留来源报告语义，不承诺实时库存。

### 1.4 `venue` —— 已在 CSV，可直进

- **存储：** **已在推荐 CSV 19 列**（`venue`）。
- **覆盖：** szyyt 58/58、szso 10/13、szbo 9/9、乐游 330/330。
- **可靠性：** 城市/Venue 由 Adapter 层固定或解析；可靠。**无需改动。**

### 1.5 `venue_hall` —— 缺失时允许为空

- **存储：** `event_json.venue_hall`；当前**未投影进 CSV**。
- **覆盖（真实）：** szyyt 58/58、szbo 9/9、乐游 15/330、szso **0/13**（合集 82/382 ≈ 21%）。
- **语义：** 具体演出厅（如「二楼金树大厅」）。缺失 = 源端无厅信息，允许为空。
- **能否直进 CSV：** 可，纯投影；缺失如实留空。

> 附：`conductor / soloists` 为展示丰富字段（M5-S0 P3 / G-SPARSE），非本次 P0 范围；但若扩列，渲染层已支持按需还原，可一并纳入或延后，本文以最小字段为限（source_url / ticket_price / venue_hall）。

---

## 2. 四来源可行动字段可用性总表

| 字段 | SZYYT (58ev) | SZSO (13ev) | SZBO (9ev) | 乐游 (330ev) | 能否进 CSV |
|---|---|---|---|---|---|
| source_url（详情/落地页） | 58/58 | 13/13 | 9/9 | 330/330 | ✅ 纯投影 |
| 独立购票链接 | ❌ 无（详情页） | ❌ 无 | ⚠️ `/piao/` 票档落地页（非直接支付） | ❌ 无 | —（缺失如实标记） |
| ticket_price | 58/58 | **0/13** | 9/9 | **0/330** | ✅ 纯投影，稀疏如实 |
| ticket_status | UNKNOWN×58 | UNKNOWN×13 | ON_SALE×9 | UNKNOWN×330 | ✅ 已在 CSV |
| venue | 58/58 | 10/13 | 9/9 | 330/330 | ✅ 已在 CSV |
| venue_hall | 58/58 | **0/13** | 9/9 | 15/330 | ✅ 纯投影，缺失空 |

**结论：** 三字段在权威数据层已就绪，仅缺投影。SZBO 是唯一「真实可售+票价+票档落地页 URL」来源；SZYYT 字段最完整但票务 UNKNOWN；SZSO/乐游缺票价。设计应保留每来源的真实可用性，不为凑数补字段。

---

## 3. 输出链路中实际丢失字段的位置（逐环节）

链路：**真实 Event → M4-S3 推荐筛选 → 推荐 CSV → 发布 → 只读消费 → 展示渲染**

| 环节 | 该环节持有哪些目标字段 | 是否丢失 |
|---|---|---|
| 权威 NDJSON `event_json`（+ SQLite events 投影） | source_url / ticket_price / venue_hall / ticket_status / venue 全持有 | 基准，未丢 |
| `run_m4_s3_recommendations.read_recommendable_rows` | 读 `event_json`，**只投影 program/performers**（`run_m4_s3_recommendations.py:60,73-74`）；`ticket_status/venue` 取自定义列 | **source_url / ticket_price / venue_hall 在此处丢弃** |
| 推荐 CSV（`_BASE_FIELDS`，19 列） | 仅 19 列，无三字段 | **端到端丢失点（结构产物）** |
| 发布 `publish_m4_s3_current.py` | 原样拷贝 CSV + 独立拷贝 `inputs/*.ndjson`（含完整 event_json） | CSV 无三字段；**但归档 NDJSON 仍持有** → 可恢复 |
| 只读消费 `read_m4_s3_current.py` | 读 19 列 CSV，`REQUIRED_COLUMNS`=同样 19 列 | CSV 无三字段，消费 JSON 亦无 |
| 展示渲染 `render_m4_s3_current.py` | **以 `latest_obs_id` 为键回查归档 `inputs/*.ndjson`，还原 ticket_price/venue_hall/source_url**（`RICH_FIELDS`，:65） | ✅ **已在此层恢复**（FROZEN，实证） |

**核心结论：**
1. **字段在权威归档层从未丢失**；真正丢失的是「**结构化 CSV / 消费 JSON 的输出投影**」这一层——`read_recommendable_rows` 未把 `event_json` 里的三字段带出。
2. **展示渲染层已经补回**（M4-S5-S2 冻结，RICH_FIELDS 回查归档 NDJSON），所以「人类可见清单」已含可行动字段；缺的是**面向下游消费/再加工的结构化数据（CSV / 消费 JSON）**。
3. **可直接透传的字段：** `ticket_status / venue`（已在 CSV）。
4. **需增加投影的字段：** `source_url / ticket_price / venue_hall`（在 `read_recommendable_rows` 投影处补 3 行）。
5. **必须修改冻结接口？** **否。** 详见 §5。

---

## 4. 最小字段投影方案

### 4.1 目标输出字段（区分详情/购票）

| 字段 | 用户用途 | 输出要求 | 语义边界 |
|---|---|---|---|
| `source_url` | 查看演出详情 | 有真实来源链接时提供 | **是「详情/落地页」，不是「购票链接」**；标签须区分 |
| `buy_url` | 进入购票页面 | **仅当有明确独立购票入口才提供**；当前**数据缺该字段 → 如实标记缺失，不伪造** | 不得用 `source_url` 冒充 |
| `ticket_price` | 判断消费成本 | 保留真实面价；**缺失保持「未知」，不伪装免费** | 字符串面价 |
| `ticket_status` | 判断售票情况 | 已在 CSV，保留现有语义 | 来源报告，不承诺实时库存 |
| `venue` | 判断演出地点 | 已在 CSV | 可靠 |
| `venue_hall` | 确认具体演出空间 | 有则给；缺失允许空 | — |

### 4.2 最小改动（opt-in 扩列，单一文件）

仅在 `scripts/run_m4_s3_recommendations.py` 的 `read_recommendable_rows` 中，把 `event_json` 里已有字段带出：

```
（在 ev = json.loads(event_json) 之后，现 program/performers 处并列）
"source_url": ev.get("source_url"),
"ticket_price": ev.get("ticket_price"),
"venue_hall": ev.get("venue_hall"),
```
并在 `_BASE_FIELDS`（现有 19 列）**末尾增加**三列 → 22 列。

**性质：**
- 纯加列，不改判定 / 窗口 / 票务语义 / 身份 / 排序，不写回，不重跑采集。
- 不改 Event Schema（三字段本就存在），不改 `recommendation_filter.py`，不改发布器（原样拷贝），不改冻结消费者 / 渲染器（见 4.3）。
- 三字段为 `opt-in`：主列表仍以推荐语义为准，票价/厅/链接为展示可行动补充，稀疏如实标注。

### 4.3 对冻结消费者 / 渲染器的影响（关键验证结论）

已无码核对：`read_m4_s3_current.py`（FROZEN，`REQUIRED_COLUMNS` 19 列）与 `render_m4_s3_current.py`（FROZEN，`REQUIRED_COLUMNS` 19 列）**只校验"必需列缺失"（`missing_cols`），不校验"多余列"**（`read_m4_s3_current.py:215-220`；`render_m4_s3_current.py:163-168`）。

→ **CSV 扩到 22 列不会使冻结消费 / 冻结渲染失败或改变语义**。因此**无需修改任何冻结接口**；扩列属向后兼容的加法投影。

> 注：M5-S0 P0 曾建议"同步 `read_m4_s3_current` 与 renderer 的 REQUIRED 列"。本文**不这样建议**：两者已冻结，且现状（缺列报错、多列容忍）已足够——若强行改冻结 REQUIRED_COLUMNS 反而扩大改动面、触碰冻结。保持冻结对象不动，仅扩运行侧投影。

### 4.4 展示侧（如需）：已在 M4-S5-S2 渲染层提供

若仅需人类清单，M4-S5-S2 已给出（冻结）：票价（缺失→「未提供」）、厅、详情链接（标签「来源页面」，非「购票」）。本设计**不重复改渲染器**。

---

## 5. 是否触及冻结边界

| 对象 | 冻结状态 | 本方案是否改动 | 说明 |
|---|---|---|---|
| Event Schema V1.1 | 冻结 | ❌ 否 | 三字段本就存在 |
| Frozen Core 7/7 | 冻结 | ❌ 否 | 不触 |
| `pipeline/recommendation_filter.py` (M4-S3-S1) | 冻结 | ❌ 否 | 判定/窗口/票务语义不动 |
| `scripts/read_m4_s3_current.py` (M4-S4-S2-S2) | **冻结** | ❌ 否 | 只校验缺列，多列容忍 → 无需改 |
| `scripts/render_m4_s3_current.py` (M4-S5-S2) | **冻结** | ❌ 否 | 同上；且其已自行还原字段 |
| `scripts/publish_m4_s3_current.py` (M4-S4-S1) | 冻结 | ❌ 否 | 原样拷贝 CSV + NDJSON，无列逻辑 |
| `scripts/run_m4_s3_recommendations.py` | **不在 M4-S4-S2-S2 冻结范围**（该记录 §七 明示不在冻结对象内）；属 M4-S3 接受链路末端 | ⚠️ 需扩 3 列 | **唯一改动点**；因属 M4-S3 接受链，按 M5-S0 P0 需负责人明确授权「仅扩列、不改判定/窗口/验证语义」 |

**结论：** 本设计**不需要修改任何冻结接口**。唯一改动点是 `run_m4_s3_recommendations.py`（非冻结对象，但属 M4-S3 接受链）——这是一个**需负责人授权的边界变更**。**本文不自行实施**，据此判定 `READY_WITH_CONCERNS`（授权后才进入实施，或采纳 4.4 现成渲染路径）。

---

## 6. 实施所需的最小文件修改范围

**若要实施扩列（待授权后）：**
| 文件 | 改动 | 冻结 |
|---|---|---|
| `scripts/run_m4_s3_recommendations.py` | `read_recommendable_rows` 增 3 个投影 + `_BASE_FIELDS` 末增 3 列（19→22） | 非冻结 |
| （可选）测试 | 新增/追加断言：CSV 含 source_url/ticket_price/venue_hall 且与 event_json 一致；冻结消费/渲染对 22 列仍 OK | — |

**不改：** 4 个冻结脚本、Event Schema、`recommendation_filter.py`、发布器、SQLite、NDJSON、Source 适配器、历史报告 / Notion。

---

## 7. 测试范围与验收条件

**测试范围（只读、离线）：**
1. `run_m4_s3_recommendations` 投影：对五份真实 NDJSON 重跑后，CSV 为 22 列，且每行 `source_url/ticket_price/venue_hall` 与 `latest_obs_id` 指向的观测 `event_json` 逐字段一致（溯源）。
2. **向后兼容**：扩列后的 CSV 仍能被**未改动**的冻结 `read_m4_s3_current.py` 正常读取 → `status=OK`、`rows` 完整、退出码 0（证明多列容忍成立）。
3. 冻结渲染器对扩列 CSV 仍渲染 OK、rich 字段还原不变。
4. 语义不变：`recommendation_status / ticket_status / ticket_label / ticket_saleable` 列与扩列前逐槽一致（扩列不改判定）。
5. 展示语义：`ticket_price` 缺失源（SZSO/乐游）如实为空/「未知」，不伪装免费；`ticket_status` UNKNOWN 不被解释为可售。

**验收条件：**
- ✅ CSV/消费/渲染输出含 `source_url`（及可用 `ticket_price`、`venue_hall`），与权威 NDJSON 一致。
- ✅ 既有 19 列语义不变，32 行 INCLUDED/OUTSIDE_WINDOW / on_sale=2 / cross_source_fid_groups=0 不变。
- ✅ 冻结消费/渲染零改动且对 22 列仍 `OK`。
- ✅ **详情 vs 购票严格区分**：`source_url` 一律标注为详情/来源页，不标记为「购票链接」；无独立 `buy_url` 数据如实标缺失。
- ✅ 不引入新数据层 / 不新增 Event 字段 / 不触冻结 / 不启 Runtime。

（以上测试为**方案说明**；本阶段不实施，实施前须获授权并另行验证。）

---

## 附：为何不选「新建独立消费/查询层」

任务 §2 要求「不新增不必要的数据层、接口或抽象」。虽然可通过新建一个只读脚本（以 `latest_obs_id` 对齐 CSV↔归档 NDJSON，仿渲染器）规避触碰 `run_m4_s3_recommendations.py`，但：这会**新增一个数据层 / 第二套投影逻辑**，与渲染器逻辑重复、易漂移；而扩列投影是**单点、最小、不重算**的加法，且消费者恰好多列容忍。故首选扩列投影；若负责人不授权扩列，则现成 M4-S5-S2 渲染输出即为最小可用可行动交付（不触任何冻结）。
