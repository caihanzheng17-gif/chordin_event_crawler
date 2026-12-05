# M4-S5-S2-S0 — 只读展示调查（READ-ONLY DISPLAY INVESTIGATION）

**任务：** M4-S5-S2-S0 只读调查 — 评估现有推荐结果如何形成最小、可读、可信的只读展示
**调查日期：** 2026-11-17
**工程根：** `<HOME>\Documents\Chordins\chordin_event_crawler`
**参照：** M4-S5-S1 真实发布与消费（负责人已接受，`CLOSED — PASS_WITH_CONCERNS`），真实运行报告 `M4_S5_S1_REAL_PUBLISH_CONSUME_RUN_REPORT.md`
**性质：** 只读调查，不实现、不写代码、不改任何冻结对象

---

## 1. 调查范围、依据和执行边界

### 1.1 范围
评估如何基于**现有推荐消费结果**（M4-S5-S1 隔离根内的真实发布归档 + 消费输出）形成**最小、可读、可信的只读展示清单**；明确数据可信度与信息缺失；比较三种最小方案；给出推荐方案与需触及冻结对象的事项边界。

### 1.2 依据（实际读取的真实对象，非推断）
- `m4_s5_s1_root_sIVxcE/` 隔离根：归档 `M4_S3_RUNS/20261117-203108-778093/`（CSV + manifest + inputs/5 NDJSON）、`M4_S3_CURRENT/current_run.json`、`consume_result.json`（32 行消费结果）。
- `.m4_s3_s4_joint_validation_20261117/joint_validation.sqlite`（含 5 源 382 events / 32 recommendable，只读查询）。
- 冻结代码实读：`scripts/run_m4_s3_recommendations.py`（CSV 投影 `_BASE_FIELDS` 19 列）、`scripts/read_m4_s3_current.py`（消费入口, `REQUIRED_COLUMNS` 19 列）、`pipeline/recommendation_filter.py`（推荐/票务标签/`ticket_saleable`）、`pipeline/sqlite_store.py`（events/observations 表结构, `source_url` 列）。
- `models/event.py`（Event V1.1 冻结 schema，含 `source_url`/`ticket_price`/`venue_hall`/`conductor`/`soloists`）、`V13_FREEZE_MANIFEST.md`（Frozen Core 7 文件清单）。
- `pipeline/quality_flags.py`（`MISSING_TICKET_URL` = `source_url` 为空）。

### 1.3 执行边界（本 S0 全部遵守）
- ✅ 只读读取现有文件/CSV/manifest/SQLite（只读 `mode=ro`）/源码。
- ❌ 未修改任何代码、测试、配置、数据库、数据文件；未修改 Event Schema / Frozen Core / M4-S3 / M4-S4 / M4-S5-S1 冻结对象。
- ❌ 未扩展 CSV 字段；未修改发布器/消费器。
- ❌ 未新建 UI/Web/API/前端/账户；未实现排序/个性化/购票/调度；未自动去重/跨源合并。
- ❌ 未访问网络、未重新采集、未运行真实发布/消费、未修改或清理 M4-S5-S1 隔离根。
- ❌ 未启动 M4-S5-S2-S1 设计；本阶段不给实现授权。

---

## 2. 当前真实消费入口与数据流

```
真实 NDJSON (5 源, REAL_RUNTIME)
   │  publish(inputs, root=<隔离根>)       # 冻结函数接缝
   │    └─ run(): 临时库 rebuild + 只读投影 events(382→recommendable 32)
   │             + recommendation_filter (INCLUDED/OUTSIDE_WINDOW/ticket_label/ticket_saleable)
   │    └─ 写 M4_S3_RUNS/<delivery_id>/m4_s3_recommendations.csv + manifest
   │    └─ 写 M4_S3_CURRENT/current_run.json (原子指针)
   ▼
隔离根归档 (M4_S3_RUNS/20261117-203108-778093/)
   │  read_m4_s3_current.py --root <隔离根>（CLI，自带 --root）
   ▼
consume_result.json  status=OK, rows=32
```

**消费入口**：`scripts/read_m4_s3_current.py`（冻结，`--root` 参数）。它只读指针→manifest→CSV，返回结构化 JSON（不重跑流水线、不触 SQLite），并做三步一致性校验。**当前只读展示的「事实来源」 = 该消费结果 / 归档 CSV（19 列投影）。**

---

## 3. CSV 实际列及关键字段填充情况

### 3.1 CSV 实际 19 列（`consume_result.json` rows[0] 键集 = `_BASE_FIELDS` = 消费器 `REQUIRED_COLUMNS`）

| # | 列 | 类别 | 32 行填充 |
|---|---|---|---|
| 1 | `source` | 溯源（内部） | 32/32 |
| 2 | `evidence_level` | 溯源 | 32/32 (REAL_RUNTIME) |
| 3 | `event_id` | 指纹 ID（内部） | 32/32 |
| 4 | `event_date` | 用户 | 32/32 (ISO YYYY-MM-DD) |
| 5 | `event_time` | 用户 | 32/32（无「待公布」；均为 HH:MM） |
| 6 | `city` | 用户 | 32/32 |
| 7 | `venue` | 用户 | 32/32 |
| 8 | `event_name` | 用户 | 32/32 |
| 9 | `music_scope` | 决策 | 32/32 (CLASSICAL) |
| 10 | `data_status` | 决策 | 32/32 (VERIFIED) |
| 11 | `ticket_status` | 决策 | 32/32 |
| 12 | `program` | 用户 | 32/32（但为长文案，见 §4） |
| 13 | `performers` | 用户 | 31/32（`888374f15d13d577` 为空） |
| 14 | `is_recommendable` | 决策 | 32/32 (=1) |
| 15 | `latest_obs_id` | 溯源（内部） | 32/32 |
| 16 | `recommendation_status` | 决策 | 32/32 |
| 17 | `review_reason` | 决策 | 32/32（多数空串） |
| 18 | `ticket_label` | 用户 | 32/32（中文标签） |
| 19 | `ticket_saleable` | 决策 | 32/32 |

### 3.2 关键结论
- **CSV 投影只含这 19 列**。`source_url`、`ticket_price`、`venue_hall`、`conductor`、`soloists` **均不在 CSV 中**。

### 3.3 对照：底层（event_json / SQLite）实际字段填充（32 recommendable，只读实测）

| 字段 | 底层是否存在 | 是否进 CSV | 32 行实际非空 | 10 INCLUDED 非空 |
|---|---|---|---|---|
| `source_url` | ✅（event_json + observations 表均有列） | ❌ | 32/32 | 10/10 |
| `ticket_price` | ✅ | ❌ | 26/32 | 6/10（SZSO 4 条为 None） |
| `venue_hall` | ✅ | ❌ | 26/32 | 6/10（SZSO 4 条为 None） |
| `conductor` | ✅ | ❌ | 24/32 | 6/10 |
| `soloists` | ✅ | ❌ | 12/32 | 4/10 |
| `source` | ✅ | ✅ | 32/32 | 10/10 |

> observations 表含 `source_url` 列且 **410/410 非空**（meet-in-shanghai 330 + szyyt 58 + szso 13 + szbo 9）。故 `source_url` 是真实存在、始终填充的底层字段，只是未被投影进推荐 CSV。

---

## 4. 十条 INCLUDED 真实记录的可读性评估

十条 INCLUDED（来自真实 CSV，`recommendation_status=INCLUDED`）：

| event_id | source | 日期 | 时间 | 场馆 | 演出者(CSV) | 票务 | 备注 |
|---|---|---|---|---|---|---|---|
| d9dd8e59120c3041 | szso | 11-22 | 15:00 | 深圳滨海艺术中心多功能厅 | 深圳交响乐团 | UNKNOWN | 无 price/hall（SZSO） |
| cd99ef5dad6fdfec | szbo | 11-22 | 19:30 | 深圳滨海艺术中心 | 《魔笛》音乐会版歌剧 | **ON_SALE** | 演出者=标题副本 |
| d53fc68a183625bf | szso | 11-27 | 20:00 | 深圳音乐厅 | 深圳交响乐团 | UNKNOWN | 与 szyyt 海之交响同场（跨源重复） |
| da6012180f3dde8e | szyyt | 11-27 | 20:00 | 深圳音乐厅 | 深圳交响乐团 | UNKNOWN | 同上场（szyyt 侧） |
| cecd23aaf11b29d5 | szbo | 11-29 | 15:00 | 深圳滨海艺术中心 | 无声之声——张楚晗… | **ON_SALE** | 演出者=标题副本 |
| ae8528d5b7727463 | szyyt | 11-29 | 15:30 | 深圳音乐厅 | 广州交响乐团 | UNKNOWN | 有 price/指挥/独奏 |
| 888374f15d13d577 | szyyt | 12-05 | 15:00 | 深圳音乐厅 | *(空)* | UNKNOWN | **performers 空**（底层有 soloists/指挥） |
| f517d741741b5373 | szso | 12-11 | 20:00 | 深圳音乐厅 | 深圳交响乐团 | UNKNOWN | 与 szyyt 布鲁克纳同场（跨源重复） |
| 7919650a9f634835 | szyyt | 12-11 | 20:00 | 深圳音乐厅 | 深圳交响乐团 | UNKNOWN | 同上场（szyyt 侧） |
| 9ab0fa3377a910cd | szyyt | 12-12 | 20:00 | 深圳音乐厅 | 扬·利谢茨基 | UNKNOWN | 有 price/hall |

### 4.1 可读性好
- 日期(`event_date`)、时间(`event_time`)、城市(`city`)、场馆(`venue`)、标题(`event_name`) 全 10 行完整、规范（ISO 日期 + HH:MM + 中文场馆名）。主要用户字段可直接展示。

### 4.2 不适合直接面向用户展示的原始值
1. **`program` 为长营销文案**：SZSO 的节目是整段介绍（实测最长 3,097 字符、中位 183 字符），含乐团史料/票务咨询语，**不适合单行展示**，需要截断或折叠（但截断是展示层选择，不改数据）。
2. **内部溯源 ID**：`event_id`（指纹）、`latest_obs_id`（`source:seq`）、`source`、`evidence_level`、`is_recommendable`、`ticket_saleable`(1/True) 为技术字段，直接展示给用户不友好（可隐式承载溯源/可保留于详细视图）。
3. **szbo 演出者=标题副本**：`cd99ef…`、`cecd23aaf…` 两行 `performers == event_name`（来源只给标题，适配器以标题填充演出者）。是数据质量怪癖，展示演出者时应避免与标题重复。
4. **`performers` 空值**：`888374f15d13d577`（纪念莫扎特）CSV 中演出者为空——而底层实际有 `soloists=李嘉龄`、`conductor=钢琴：黄家正`。**若只看 CSV，这一行无演出者信息**；需要底层补充字段才可读。
5. **`review_reason` 空串**：对端用户不必暴露空原因。

### 4.3 结论
现有 CSV 已能支撑「最小可读清单」的骨架（日期/时间/城市/场馆/标题/票务标签），但**演出者、票价、厅、指挥/独奏、来源 URL 等可读/可行动字段在 CSV 中缺失或为旧数据质量怪癖**，无法在不补底层读取的前提下完整呈现。

---

## 5. source_url 与明确购票 URL 的区别及实际证据

### 5.1 底线原则（必须遵守）
**不得把来源页面 URL 自动称为购票链接。** 需区分「来源/详情页 URL」与「明确购票 URL」。

### 5.2 实际证据（10 INCLUDED 的 `source_url` 值，来自底层 event_json）
| source | 实际 URL 形态 | 判定 |
|---|---|---|
| szyyt | `https://www.szyyt.com/performance/show_...` | **演出详情页**（`performance/show_`），非结账/购票流转页 |
| szso | `http://www.sso.org.cn/infodetail.action?id=...&pid=305` | **信息详情页**（`infodetail`）。且 SZSO 源头历来**无票价/无购票 URL**（既有 recon 结论），此页只是节目信息页 |
| szbo | `http://www.szbo.com.cn/piao/4/24344.html` | `/piao/` 路径 = 票务页，**接近购票入口**，但仍为页面而非确认可购的 checkout；且是否“可售”应以 `ticket_status` 为准，而非 URL 存在 |

### 5.3 工程语义
- 底层把 `source_url` 视为唯一「购买/购票指针」（`quality_flags.py`：`MISSING_TICKET_URL` = `source_url` 为空；`event_diff` 的 `ticket_url_changed` 即 `source_url` 变化）。
- 但**该 URL 只是“可通往购买流程的来源页”，逐个来源的 URL 形态不同，不能统一断言为“购票链接”**。szyyt/szso 是详情页；szbo 是票务页。
- `ticket_status`（而非 URL）是「可售」的判定依据：`ticket_saleable=True` 仅当 `ticket_status == ON_SALE`（冻结 filter 规则）。

### 5.4 建议
展示 `source_url` 时标注为**「来源页面」**（或按来源细分），不得标注「购票」；可售性一律用 `ticket_status`/`ticket_label`。`source_url` 可读但需在展示层诚实命名。

---

## 6. 票务状态分布和建议呈现原则

### 6.1 本次真实样本分布（32 行）
- `ticket_status`: **UNKNOWN = 30**、**ON_SALE = 2**（szbo 魔笛 + 张楚晗）。
- `ticket_label`: 票务未知 = 30、来源报告可售 = 2。
- 未见 `FREE_RESERVATION` / `SOLD_OUT` / `NOT_ON_SALE` / `CLOSED`（这些是合法 TicketStatus 枚举值，但本次 32 行真实交付未出现）。

### 6.2 建议呈现原则（冻结 filter 语义 + 信任要求）
1. **不得把 `UNKNOWN` 显示为“可购票”**。UNKNOWN → 一律标「票务未知」（ticket_label），与 `ticket_saleable=False` 一致。
2. **不得依据 source_url 推断可售**。可售判定唯一来源 = `ticket_status == ON_SALE`。
3. **ON_SALE → 「来源报告可售」**（`来源报告可售` 标签已冻结），需注明是“来源报告”，非实时库存承诺。
4. 若未来出现 `FREE_RESERVATION` → 「需预约」（不在可售子集内），不得归入可购。
5. 展示至少两态可见：`可售(ON_SALE)` / `票务未知(UNKNOWN)`，其余枚举按标签就位即可。

> 底层实测：32 行 `data_status` 全为 `VERIFIED`；因此「票务未知」不代表数据未核验，只是**源端未报告可售状态**——展示措辞可补充“来源未提供可售状态”，与“数据不可信”区分开。

---

## 7. 重复演出与信息缺失的实际情况

### 7.1 跨源相似/重复演出（真实存在）
本次 INCLUDED 内两对**同音乐会、跨源重复**（不同 event_id，未被合并）：
- **海之交响**：szso `d53fc68a…`（11-27 20:00）+ szyyt `da6012180f…`（11-27 20:00）。
- **布鲁克纳的浪漫**：szso `f517d741…`（12-11 20:00）+ szyyt `7919650a9…`（12-11 20:00）。

OUTSIDE_WINDOW 内另有「拉赫林的疯狂一日」组：szso 单条“疯狂一日”（4 场） vs szyyt “疯狂一日Ⅰ/Ⅱ/Ⅲ”（3 场拆分）——**同一演出在 szso 合场、在 szyyt 拆场**，标题不同、fingerprint 不同，未被判定重复。

**为何未合并**：`event_id` 是指纹 F-id。两源标题不同（szso「海之交响」vs szyyt「深圳交响乐团2026-2027乐季——海之交响」），F-id 不同 → 无跨源匹配依据。当前**跨源可靠匹配依据薄弱**（跨语言 + 标题差异），不得自动合并。

### 7.2 缺失/不一致信息（实测）
- `performers` 空：`888374f15d13d577`（CSV 中空，底层有 soloists/指挥）。
- `ticket_price` / `venue_hall`：SZSO 4 条均为 None（源头无票价/无厅名拆分），而 szyyt 同场有票价/厅。
- szbo `performers`=标题（数据怪癖）。
- 票价/厅的“同场不同源”填充不一致（如海之交响：szyyt 有 price/hall，szso 无）。

### 7.3 建议
- 最小展示**必须保留 `source` 来源标记**：同一演出多源出现时并列展示、各自标注来源，不得静默去重/合并。
- 对重复与缺失**透明呈现**：可加“同场多来源”提示；缺失字段显示「未提供」而非留空。
- 不改变 `event_id`、不做跨源推断。

---

## 8. CSV 与底层数据之间的字段差距

| 需求字段 | 底层(event_json/SQLite) | 消费 CSV 投影 | 差距 |
|---|---|---|---|
| source_url | ✅ 32/32（observations 410/410） | ❌ 无 | **存在但未投影** |
| ticket_price | ✅ 26/32 | ❌ 无 | **存在但未投影** |
| venue_hall | ✅ 26/32 | ❌ 无 | **存在但未投影** |
| conductor | ✅ 24/32 | ❌ 无 | **存在但未投影** |
| soloists | ✅ 12/32 | ❌ 无 | **存在但未投影** |
| performers | ✅ 31/32 | ✅ 31/32 | 基本齐；1 行空（底层有独奏） |
| event_date/time/city/venue/event_name | ✅ | ✅ | 齐 |
| program | ✅ | ✅ | 齐（长文案） |
| ticket_status / ticket_label / ticket_saleable | ✅ | ✅ | 齐（决策三件套） |
| event_status | ✅（底层） | ❌ 无 | **存在但未投影**（本样本无取消/延期信号） |

**结论**：可行动维度（来源 URL、票价、厅别、指挥/独奏、演出来源状态）**底层均有字段，但均未被投影进消费 CSV**。要从只读展示中呈现这些，必须**额外只读读取底层 event_json（既有 joint-validation SQLite / 归档 inputs NDJSON）**，或为消费链新增投影（触及冻结对象——不建议）。展示层补充读取是唯一不改冻结对象即可拿到这些字段的途径。

---

## 9. 三种最小展示方案比较

| 维度 | 方案1：纯文本/Markdown 只读清单 | 方案2：独立只读渲染脚本 | 方案3：其他必要最小方案 |
|---|---|---|---|
| 数据来源 | 现有消费 CSV（19 列） | 现有消费 CSV + 只读读底层 event_json（补 source_url/price/hall/conductor/soloists） | = 方案2 的变体（如仅清单仅用 CSV，另存“来源页”指引） |
| 是否需新增代码 | 否（手工/一次 markdown） | 是（**新增**一个小脚本，非改冻结对象） | 是（少量） |
| 是否触及冻结对象 | 否 | **否**（新脚本只读既有冻结数据；不改 consumer/publisher/filter/sqlite_store/Event） | 否 |
| 票务状态与缺失清晰呈现 | 可（ticket_label 已有），但演出者空/票价/厅/URL 等缺失无法补 | **可**：票务用 ticket_label；缺失字段标「未提供」；可展示来源 URL（标注“来源页面”） | 可 |
| 能否呈现 source_url/票价/厅/指挥/独奏 | **否**（CSV 无） | **能**（只读底层） | 部分 |
| 维护成本 | 极低（文档） | 低（单一只读脚本，无依赖框架） | 低 |
| 是否适合当前 Chordins 阶段 | 是（立即零代码） | **是**（最小、可读、可信所需） | 是 |

> 明确：方案均**不需要** Web 框架 / API / 前端 / 账户 / 数据库写入。方案 3 若无实质增益则并入方案 2。

---

## 10. 推荐方案及理由

**推荐：方案 2（独立只读渲染脚本）为首选；方案 1（纯 Markdown 清单）作为零代码的即刻 fallback。**

理由：
1. **方案 2 是唯一能诚实呈现「可行动信息」的选项**：`source_url`、`ticket_price`、`venue_hall`、`conductor`、`soloists` 在底层真实存在（§8）但 CSV 未投影；只有新脚本只读读底层 event_json 才能补上，从而满足“可读、可信”。
2. **不触及任何冻结对象**：新脚本只读既有 joint-validation SQLite / 归档 NDJSON，不改 consumer/publisher/filter/sqlite_store/Event/Frozen Core；符合全部冻结边界（§11）。
3. **可承载信任语义**：票务状态用冻结 `ticket_label`；`source_url` 标注「来源页面」而非「购票」；UNKNOWN 不显示为可购；严格保留 `source` 来源标记、不自动合并跨源重复（§5/§6/§7）。
4. **维护成本低、无 UI 框架/数据库写入**，契合当前阶段。
5. 方案 1 适用于“今天就要一份人读清单”且可接受字段缺失的表达；方案 2 是正式化首选。

> 本阶段**只给出推荐，不进入实现**；是否启动方案 2 的实现属 M4-S5-S2-S1 设计阶段决策，由负责人另授权。

---

## 11. 需要触及冻结对象的事项及其边界

**下列事项若要在只读展示中实现，会触及冻结对象（本 S0 一律不做，仅登记为边界）：**
| 事项 | 触及的冻结对象 | 边界说明 |
|---|---|---|
| 把 source_url/price/hall/conductor/soloists 加入推荐 CSV | `_BASE_FIELDS` / 消费器 `REQUIRED_COLUMNS` 投影 → 改 `run_m4_s3_recommendations.py` / `read_m4_s3_current.py` | **冻结，禁止**；属 M4-S5-S1 边界 |
| Event Schema 加字段 | `models/event.py`（Frozen Core 7 之一） | **冻结，禁止**；底层已有这些字段，无需加 |
| 改票务判定/标签 | `recommendation_filter.py`（M4-S3 冻结） | **冻结，禁止** |
| 自动去重/跨源合并 | 涉及 dedup/identity（Frozen Core） | **冻结，禁止**且无匹配依据（§7） |
| 消费器改为输出更多列 | `read_m4_s3_current.py`（M4-S4-S2-S2 冻结） | **冻结，禁止** |

**可行且不触及冻结对象的路径**：新建**独立只读渲染脚本**，直接只读读取既有归档 CSV + 既有 joint-validation SQLite 的 `event_json`（只读），在展示层组装 source_url/票价/厅/指挥/独奏等——纯读，无写，不改任何冻结对象。
> 这是“不改消费链、不改 Event、不投影进 CSV”前提下拿到底层可行动字段的**唯一**合规途径。`source_url`/票价等仍以“只读展示”方式呈现，不落库、不变更任何冻结数据。

---

## 12. 未解决问题和后续决策点

1. **展示数据源取用位置**：渲染脚本读「归档 inputs NDJSON」还是「joint-validation SQLite」？（两者底层字段一致；NDJSON 是已发布归档内审计副本，SQLite 是联合验证库——需在 S1 定夺以对齐“只读、可溯源”。）
2. **source_url 的信任措辞**：统一标「来源页面」；是否按来源细分（szyyt/szso 详情页 vs szbo 票务页）——产品措辞决策。
3. **跨源重复的并列展示形式**：仅保留来源标记并列（推荐），是否提示“可能同场”——需负责人确认口径（不自动合并是底线）。
4. **缺失字段的呈现措辞**：`未提供` vs 折叠/隐藏；SZSO 无票价/厅、performers 空的处理。
5. **`event_status`**（底层有、CSV 无）是否需要在展示中引入「取消/延期」提示（本样本无，但属可行动信息）。
6. **是否引入 UTF-8 输出约定**：渲染脚本 stdout 在 GBK 机器须 `PYTHONUTF8=1`（M4-S5-S1 §五已知项），展示产物应落盘为 UTF-8 文件以规避。
7. **隔离根处置**：本次消费产物与归档保留（负责人已定 CLOSED）；展示脚本若产出报告放于何处（工程根 vs 隔离根）待定。

---

## 13. 明确结论

**`READY_WITH_CONCERNS`**

- **可安全进入 M4-S5-S2-S1 设计**：基于现有真实消费结果可形成最小只读展示，推荐方案 2（独立只读渲染脚本）可在不触及任何冻结对象的前提下，呈现含 source_url/票价/厅/指挥/独奏的可读、可信清单。
- **关注点（须在设计中落实）**：
  1. **字段差距**：可行动字段在底层存在但**未被 CSV 投影**，展示必须走“新脚本只读读底层 event_json”路径（不扩 CSV、不改 consumer）。
  2. **source_url ≠ 购票链接**：须标「来源页面」，不可售判定不以 URL 为据。
  3. **票务信任**：UNKNOWN（占 30/32）不得显示为可购；可售仅以 `ticket_status==ON_SALE`/`ticket_label` 为准。
  4. **跨源重复真实存在**（海之交响、布鲁克纳的浪漫各两源）：保留 source 标记、不自动合并、透明呈现缺失。
  5. **原始值不适直展**：`program` 长文案、内部 ID、szbo performers=标题、performers 空——展示层需处理，不改数据。
- **边界遵守**：本 S0 纯只读，未修改任何代码/测试/数据库/冻结对象/隔离根/Notion，未实现、未设计 S1，未给实现授权。

> 结论基于对 M4-S5-S1 隔离根真实归档/消费结果、联合验证 SQLite、冻结代码与 Event schema 的实读，非推断。是否启动 M4-S5-S2-S1 由负责人独立审查后决定。
