# M4-S5-S2-S1 — 独立只读展示脚本 设计（READ_ONLY_RENDERER_DESIGN）

**阶段：** M4-S5-S2-S1（设计阶段，不实现）
**设计日期：** 2026-11-17
**修订版：** 按负责人独立审查意见修订四处（①错误处理两级化 §11；②两项最小一致性检查 §11.3；③delivery_id 绑定规则 §10.3/§12；④删除 `--today` §12/§10.3）。本修订仅改本文档，未实现渲染脚本。
**工程根：** `<HOME>\Documents\Chordins\chordin_event_crawler`
**前置：** M4-S5-S1 `CLOSED — PASS_WITH_CONCERNS`；M4-S5-S2-S0 `READY_WITH_CONCERNS`（已独立接受）
**性质：** 纯设计 + 只读取证。未修改任何代码/测试/数据库/冻结对象/隔离根/Notion；未创建脚本/测试；未运行真实发布/消费/采集；未启动 S2。

---

## 1. 阶段目标与边界

### 1.1 目标
设计一个**独立只读渲染脚本**，将某次 M4-S4 发布归档中的推荐结果转化为**人可直接阅读的演出清单**。设计要点：
- 展示结果绑定**明确 `delivery_id`**；
- **不依赖某个历史联合验证 SQLite**；
- 不修改任何冻结对象；
- 不改变推荐资格、票务判断、跨源身份语义；
- 不引入 Web/API/UI/数据库写入。

### 1.2 边界（全部遵守）
- **只读**：`models/event.py`、Frozen Core 7（`dedup.py`/`identity.py`/`event_diff.py`/`event_lifecycle.py`/`quality_flags.py`/`validate.py`）、`run_m4_s3_recommendations.py`、`publish_m4_s3_current.py`、`read_m4_s3_current.py`、`recommendation_filter.py`、`sqlite_store.py` 一律不写。
- 不扩展推荐 CSV 的 19 列；不改 manifest 契约。
- 展示脚本**新增**、独立于冻结链（见 §12），不触碰冻结脚本。

---

## 2. 当前真实发布归档结构（实测）

真实归档 `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261117-203108-778093/`（本次取证对象）：

```
<delivery_id>  = 20261117-203108-778093
├── m4_s3_manifest.json       # rebuild=PASS; counts{runs_rebuilt:5,observations:410,events_projected:382,recommendable_rows:32}
│                             #  status_counts{OUTSIDE_WINDOW:22,INCLUDED:10}; on_sale_subset_count:2
├── m4_s3_recommendations.csv # 19 列, 32 数据行, UTF-8 BOM
└── inputs/                   # 5 份 NDJSON（审计副本，byte-identical 到源）
    ├── szyyt-e52edf8d377648918cbdf0a025abd492.ndjson (30 event 记录)
    ├── szyyt-fee84db60d22424abd18b174f69c69dd.ndjson (28 event 记录)
    ├── szso-d8e546d89f7d4b60891698c2a156d9f8.ndjson (13 event 记录)
    ├── meet-in-shanghai-89e0a5d9453a49e4a754eb2fbae8fb55.ndjson (330 event 记录)
    └── szbo-6a33e1cb2c43423c8ba0888d10b24ceb.ndjson (9 event 记录)
```

**NDJSON 内部结构（关键解析事实）：**
- 每份文件有**恰好 2 条非观测行**：1 条 `type=run_header` + 1 条 `type=run_meta`（均无 `event_json`）。
- 其余为 **`type=event` 的观测记录**：`obs_id`、`run_id`、`seq`、`observed_at`、`source`、`source_url`、`snapshot_hash`、`event_json`（完整 Event schema，含 `source_url`/`ticket_price`/`venue_hall`/`conductor`/`soloists`）。
- 每份文件内 `run_id` 唯一（等于文件名 hash），`event` 记录数 = 330/9/13/30/28 = **410**，与 manifest `observations:410` **完全一致**。
- **渲染器必须先过滤 `type=="event"`（或跳过 run_header/run_meta）**，否则会把 2 条元数据行误当观测。

### 2.1 CSV 19 列（契约）
`source, evidence_level, event_id, event_date, event_time, city, venue, event_name, music_scope, data_status, ticket_status, program, performers, is_recommendable, latest_obs_id, recommendation_status, review_reason, ticket_label, ticket_saleable`

---

## 3. 三种方案比较（A/B/C）

| 判据（优先级从高到低） | 方案A 归档NDJSON | 方案B 外部联合验证SQLite | 方案C 仅CSV |
|---|---|---|---|
| ① 数据与 delivery_id 绑定 | ✅ 归档是 delivery_id 的固有部分 | ❌ 该 SQLite（如 `.m4_s3_s4_joint_validation_20261117/…`）**不属于**每次发布归档的固定组成 | ✅ 归档 CSV 属于 delivery_id |
| ② 不依赖外部历史产物 | ✅ 无外部依赖 | ❌ 依赖一个可能缺失/过期/不匹配的历史库 | ✅ |
| ③ 对应关系可验证 | ✅ **已实证 32/32**（§4） | ⚠️ 需额外元数据才可证明 SQLite↔delivery_id 同批；当前无该元数据 | ✅（但无底层补字段能力） |
| ④ 不重新计算推荐资格 | ✅ | ✅ | ✅ |
| ⑤ 不修改冻结对象 | ✅ | ✅ | ✅ |
| ⑥ 可实现丰富字段(source_url/price/hall/指挥/独奏) | ✅ 从 event_json 读到 | ✅ | ❌ 无法 |
| 实现复杂度 | 中（NDJSON 解析 + latest_obs_id 索引） | 中（额外依赖管理复杂） | 低 |

**结论：方案 A 优。** 它在所有优先判据上均满足且唯一同时满足「绑定 delivery_id + 无外部依赖 + 可补丰富字段」。方案 B 因「SQLite 非归档固定组成、delivery_id 对应性无从证明」被否决为首选。方案 C 保留为「零补充字段的降级路径」（§10）。

---

## 4. CSV ↔ NDJSON 对应关系的实际证据（核心证明）

**如何从五份 NDJSON 还原 CSV 对应 event：用 CSV 的 `latest_obs_id`（格式 `<run_id>:<seq>`）作唯一键。**

对真实归档 32 行推荐逐条实测：

| 实测项 | 结果 |
|---|---|
| 32 行 `latest_obs_id` 均可拆出 `run_id` + 整数 `seq` | ✅ 32/32 |
| `run_id` 唯一命中一份 NDJSON 文件 | ✅ 32/32（无缺失、无歧义） |
| 该文件内存在 `seq` 对应观测记录 | ✅ 32/32（无缺失） |
| 命中的观测 `event_json.event_id` == CSV `event_id` | ✅ **32/32 完全一致** |
| 命中的观测能提供丰富字段(source_url/ticket_price/venue_hall/conductor/soloists) | ✅ 32/32 至少一项非空 |
| 从 NDJSON 读出的丰富字段 vs 联合验证 SQLite 逐字段 | ✅ **0 差异** |

### 4.1 结论
CSV 与 NDJSON 的对应关系**已被实证可靠建立**：`latest_obs_id → (run_id, seq)` 是稳定、无歧义、可重复的键。渲染器据此可 100% 还原每条推荐对应的底层观测，且抽出的丰富字段与既有 SQLite 完全一致，证明 NDJSON 是忠实、自足的数据源。

---

## 5. 多 observation 与 latest_obs_id 的语义分析（关键）

### 5.1 现状：同一 F-id 确有多条 observations
实测：**32 条推荐中有 28 个 szyyt F-id 同时出现在两份 szyyt NDJSON 运行**（`e52edf8d…` phase2_s3 与 `fee84db6…` phase2_s6）——正是「同一 F-id 多条 observations」情形。

### 5.2 语义：`latest_obs_id` 是冻结流水线已算好的权威「最新观测」指针
- `events.latest_obs_id` 由 `sqlite_store` 的 events 投影在**重建时**决定（同 event_id 按 `observed_at/run_id/seq` 三序取最后），并原样写入 CSV 的 `latest_obs_id` 列。
- 因此渲染器**不需要、也不应该**自己从 NDJSON 里「推断最新」——只需**逐字使用 CSV 的 `latest_obs_id`** 定位观测即可。
- 实测证明这不会取错：所有 28 个多运行 F-id 的 `latest_obs_id` 都正确指向较新运行（fee84d），且 event_id/丰富字段全部对上（§4）。

### 5.3 误取旧记录风险 = 0（前提：遵循 latest_obs_id）
- 若渲染器改用 `event_id` 从 NDJSON 查找，会因多运行产生歧义（无从判断哪条是 `latest`）——**禁止**。
- 用 `latest_obs_id` 定位则无歧义：`(run_id, seq)` 在归档内唯一（每 run 内 seq 唯一，实测 330/330、9/9…均唯一）。
- **遵守「最新观测语义」的方式 = 忠于 CSV 的 latest_obs_id**，不新增推断规则。

### 5.4 一致性保证
读取结果与发布时推荐记录一致，因为 CSV 的 `latest_obs_id` 与 NDJSON 观测同源于一次真实 `run()`（同 delivery_id、同输入、同 rebuild）。这是构造性同次，非近似。

---

## 6. 推荐数据源及选择理由

**推荐数据源：方案 A — 该 `delivery_id` 归档内的 `inputs/` NDJSON + 归档 `m4_s3_recommendations.csv` + `m4_s3_manifest.json`。**

理由（对应 §1/§3 优先级逐条）：
1. **与 delivery_id 绑定**：归档目录即 delivery_id，三者天然同批。
2. **无外部产物依赖**：不引用任何联合验证 SQLite / 其他 run 目录。
3. **对应关系已实证**（§4/§5）：经 `latest_obs_id` 实现 32/32 可靠还原。
4. **不重算推荐资格**：推荐状态直接用 CSV 的 `recommendation_status`/`ticket_label`/`ticket_saleable`，不重跑 filter。
5. **不修改冻结对象**：渲染脚本只读归档，独立新增。
6. **复杂度最低且可补丰富字段**：一次 NDJSON 索引 + latest_obs_id 查找即可。

> 明确限制声明：本设计不新增任何跨源合并/事件身份规则；F-id 语义一律来自 CSV（`event_id`）+ `latest_obs_id`，均冻结链产出，渲染器只消费不推断。

---

## 7. 最小展示字段定义

### 7.1 必需字段（均来自 CSV 19 列，无需底层）
| 展示名 | 来源列 | 说明 |
|---|---|---|
| 演出日期 | `event_date` | ISO YYYY-MM-DD |
| 演出时间 | `event_time` | HH:MM |
| 城市 | `city` | 如 深圳 |
| 场馆 | `venue` | 如 深圳音乐厅 |
| 演出名称 | `event_name` | 原样 |
| 演出者 | `performers` | 缺失→未提供（见 §7.3） |
| 节目 | `program` | 见 §7.4 |
| 票务状态 | `ticket_label`（+`ticket_status`） | 见 §8 |
| 来源标记 | `source` | 如 szyyt/szso/szbo |

### 7.2 可选补充字段（仅当底层可靠且已对应，方案 A 下可提供）
| 展示名 | 来源（底层 event_json） | 填充（32 行实测，S0） |
|---|---|---|
| 票价 | `ticket_price` | 26/32（SZSO 4 行无） |
| 场馆厅别 | `venue_hall` | 26/32（SZSO 4 行无） |
| 指挥 | `conductor` | 24/32 |
| 独奏者 | `soloists` | 12/32 |
| 来源页面 URL | `source_url` | 32/32（标注「来源页面」，§8.4） |

> 可选字段仅在**通过 §5 成功定位观测并读取 event_json 时**显示；若底层对应不可用，则整体标记补充字段不可用（§11），不逐字段拼接。

### 7.3 缺失规则（统一策略，不推断）
- 缺失字段显式「未提供」，或对次要字段采用合理隐藏；**绝不**：
  - 从标题推导演出者；
  - 从上下文猜指挥/票价/厅别；
  - 把空串当有效内容；
  - 修改原始 event_json。
- `performers` 空（如 `888374f15d13d577`）：显示「未提供」，可额外展示底层的 `soloists`（若存在则补独奏者，但演出者仍按缺失处理，不混同）。

### 7.4 节目文案（长营销文案）
- **清单摘要**：`program` 若超过阈值（如 120 字符）则在清单中截断并加「…」提示（如「完整节目见详细视图」）。
- **完整节目文本**：提供可选「详细视图」段（完整原文，不改写）。
- 截断只在**展示层**进行，不修改原始 `program`（源数据零改动）。
- 截断是纯展示策略，与推荐/身份语义无关。

---

## 8. 票务状态与来源 URL 呈现规则

### 8.1 完全遵守冻结推荐筛选语义
| `ticket_status` | `ticket_label`（冻结标签，直接采用） | 展示 |
|---|---|---|
| `ON_SALE` | 来源报告可售 | 明确「来源报告可售」，注明来源报告、非实时库存承诺 |
| `UNKNOWN` | 票务未知 | 显式「票务未知」，**绝不显示为可购** |
| `FREE_RESERVATION` | 需预约 | 「需预约」（不在可售子集） |
| 其他 | 已有 `ticket_label` | 原样采用，不自行创造映射 |

### 8.2 禁止项
- 不把 `UNKNOWN` 解释为可售。
- 不因存在 `source_url` 就显示可购。
- 不把来源页面 URL 称为购票链接。
- 不承诺实时库存。
- 不重算 `ticket_saleable`（直接用 CSV 值；`ticket_saleable=True` 仅当 `ticket_status==ON_SALE`，冻结语义）。
- 不修改 `ticket_status` / `ticket_label`。

### 8.3 分布参考（本次真实样本）
UNKNOWN=30 / ON_SALE=2；全部 `data_status=VERIFIED`。故「票务未知」应措辞为“来源未提供可售状态”（非数据不可信）。

### 8.4 来源 URL 统一命名
- 统一展示名 = **「来源页面」**。
- 若 URL 形态无法确认是购票入口（本样本：szyyt/szso 为详情页、szbo 为 `/piao/` 票务页），一律**不得用「购票」标签**。
- 展示时与 `ticket_status` 解耦：有无 URL 都不影响可售判定。

---

## 9. 跨源重复呈现规则

S0 已确认两组真实跨源相似演出（INCLUDED 内）：**海之交响**（szso `d53fc68a…` + szyyt `da6012180…`，同 11-27）、**布鲁克纳的浪漫**（szso `f517d741…` + szyyt `7919650a9…`，同 12-11）——不同 source、不同 event_id。

设计规则：
- 每条推荐**保留自身来源**：清单以行为单位列出，`szyyt` 与 `szso` 版本各自成行、各自标注 `source`。
- 不修改 `event_id`；不自动去重；不自动合并；不自推“同一演出”。
- 可提供**非确定性提示**（如两行同日期同标题时并列展示），但提示**不得变成合并结论**，且无可靠匹配依据时不加重复识别机制。
- 首版：只展示来源 + 各行独立，不引入跨源匹配逻辑。

---

## 10. 输出格式及路径设计

### 10.1 输出形式比较
| 形式 | 判定 |
|---|---|
| 1. Markdown 文件 | ✅ **首选**（人读友好、可含详细视图、易检视） |
| 2. 终端可读文本 | ❌ **首版不实现**（只输出 Markdown 文件）|
| 3. HTML 静态 | ⚠️ 仅确有必要才考虑；本阶段不建议，避免被误引向 Web |

推荐：默认输出 **Markdown 文件**。**首版只输出 UTF-8 Markdown 文件，不实现终端文本模式**（去掉旧版 `--format text` 分支，见 §12）。

### 10.2 不可引入
Web 框架 / HTTP 服务 / API / 前端工程 / 用户账户 / 数据库写入 / 实时刷新 / 自动调度。

### 10.3 输入与 delivery_id 绑定规则
- 输入为一个**明确的归档目录**（`--archive`），如 `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261117-203108-778093`。渲染器以归档目录为唯一数据源。
- **`delivery_id` 从归档目录名取得**（目录名即 delivery_id，与发布器 `_delivery_id`/`run_id` 一致）。不提供/不依赖其它方式推定 delivery_id。
- 输出清单**头部**必须记录该 `delivery_id`，与目录名一致。
- **manifest 目前不含 `delivery_id` 字段**（实测：`m4_s3_manifest.json` 顶层仅有 `inputs/run_id_conflicts/cross_source_fid_groups/local_today/rebuild/counts/status_counts/on_sale_subset_count/warnings`）。因此：
  - 若未来某 manifest 已含 `delivery_id`，渲染器必须校验其与目录名**一致**，不一致视为整体阻断；
  - 若 manifest 不含此字段（当前真实情况），**不得修改 manifest 契约、不得自行补字段**，`delivery_id` 仅以目录名为准。
- **日期窗口信息**：manifest 本身不含“推荐窗口”日期范围字段，仅含 `local_today` 与 `status_counts`（INCLUDED/OUTSIDE_WINDOW）。渲染器**原样展示** manifest 中存在的这类信息；manifest 没有的信息（如“窗口起止”），**不展示、不推算**。渲染器**绝不重新计算推荐窗口**，也不改变原始推荐结果（不引入 `--today`，见 §12）。
  > 更正历史表述：本文档旧版 §10.3 曾称“窗口（取自 manifest）”，与真实 manifest 结构不符；经核 `run_m4_s3_recommendations.py` 的 manifest 构造（§93–145），manifest 无窗口字段，已修正为本条。

### 10.4 输出路径
- 建议**独立于不可变归档**，如 `M4_S5_S2_rendered/<delivery_id>/…`，或调用方指定的 `--out` 目录。
- **绝不写入/覆盖/修改/删除归档目录**（`M4_S3_RUNS/<id>/` 及 `inputs/` 只读）。

### 10.5 编码
- 输出文件用 **UTF-8**（Python 打开写 `encoding="utf-8"`）。首版仅落盘 Markdown 文件，无终端 stdout 文本打印面，规避 Windows GBK stdout 问题（M4-S5-S1 §五：本机 stdout=gbk，含 `•` 的 JSON 在 GBK 下报错）。

### 10.6 读取失败
明确报错并退出非零；**不生成看似成功的空清单**（见 §11）。

---

## 11. 统一错误处理策略（两级，最小化、不设过度防御）

错误处理**区分两级**：整体阻断错误与丰富字段降级错误。目的：凡破坏“生成正确清单”前提的错误**整单停止**；凡仅影响“可选丰富字段”的错误**保留 CSV 已有字段、降级生成基础清单**，绝不伪造或静默吞掉细节。

### 11.1 整体阻断错误（报错 + 非零退出 + 不生成清单）

| 检查 | 失败行为 |
|---|---|
| manifest 不存在或 `rebuild != "PASS"` | 报 `ERROR_MANIFEST_NOT_PASS`，整体停止 |
| CSV 不存在、无法读取或不符合既有 19 列契约 | 报 `ERROR_CSV_INVALID`，整体停止 |
| 归档路径无效（非目录 / 缺少 `manifest`+`CSV`+`inputs/`） | 报非法输入，整体停止 |
| delivery_id 无法确定（目录名不可解析） | 报非法输入，整体停止 |
| 必需输入文件（manifest / CSV / inputs NDJSON）无法读取 | 报读取失败，整体停止 |
| 外层 NDJSON 文件或记录**无法解析**（非合法 JSON 行 / `type` 无法判定 / 结构残缺） | 报解析失败，整体停止 |
| **无法完成观测计数**（任一 `inputs/*.ndjson` 计数失败、或无法以 `type=="event"` 精确统计出观测数） | 报计数失败，整体停止 |

> 分级判据（语义明确）：**外层**（文件、每行记录本身）无法解析或无法完成计数 → **整体阻断**（见本表）；**外层记录有效、仅单条 `event_json` 缺失或不可用** → **丰富字段降级**（见 §11.2）。外层可解析性是确定“清单能否生成”的前提，故一律阻断而不降级。

命中任一整体阻断错误：**明确报错并退出非零，不产出任何清单**（绝不生成看似成功的空清单）。

### 11.2 丰富字段降级错误（保留 CSV 必需字段，继续生成基础清单）

| 检查 | 失败行为 |
|---|---|
| `latest_obs_id` 无法定位到观测 | 标记该行丰富字段不可用，**不猜测、不静默取第一条、不回退历史 SQLite**；继续生成基础清单 |
| 定位到观测的 `event_id` 与 CSV `event_id` 不一致 | 同上：该行丰富字段标记不可用，**不得把不匹配记录的丰富字段展示到该推荐行** |
| NDJSON 丰富字段不可用（**外层记录有效**，但单条 `event_json` 缺失或不可用） | 同上，该行标记不可用 |
| 观测索引存在无法安全处理的异常 | **任何 `obs_id` 重复均属整体阻断，不在此降级（见 §11.3）**；除此以外的索引异常按本表降级或整单停止，绝不静默覆盖 |

降级语义统一为：
- 保留 CSV 已有字段（19 列契约的必需字段照常展示）；
- **明确标记**丰富字段不可用（如该行注明“丰富字段不可用”+ 具体失败原因）；
- **记录具体失败原因**（写日志/清单附注），不静默吞掉；
- **绝不把不匹配记录的丰富字段拼接/展示到该推荐行**；
- 绝不回退到历史联合验证 SQLite 补数据。

> 降级策略与 §3 方案 C（仅 CSV）一致：方案 A 是本设计首选，但其失败时以「仅 CSV 必需字段」为基础清单继续，而不是整体失败。仅当 11.1 整体阻断错误命中时才整单停止。

### 11.3 两项最小一致性检查（仅限归档完整性 + 索引可靠性，不扩展为通用防御框架）

这两项检查**只**用于确认归档数据完整与观测索引可靠，供渲染前的“数据可信前提”把关；**不**扩展为通用防御框架，不承担任何推荐资格/身份/票务重新验证职责。

| 检查 | 规则 | 失败行为 |
|---|---|---|
| 观测总数一致 | 所有 `inputs/*.ndjson` 中 `type=="event"` 的记录总数 **必须等于** `manifest.counts.observations` | 视为整体阻断（归档不完整），报错并整单停止 |
| `obs_id` 唯一 | 建立观测索引时，`obs_id` 必须唯一；**重复键不得静默覆盖** | **任意重复 `obs_id` 均视为整体阻断**：如实报错并整单停止，**不允许覆盖、不允许任选其一、不允许继续生成清单** |

- 计数口径以 `type=="event"` 为准（自动跳过 `run_header`/`run_meta` 及未知 `type` 行，见 §2）。
- 这两项与 §4/§5 的 `latest_obs_id` 定位正交：先做计数/唯一性确认，再做逐行定位。
- **`obs_id` 重复不被当作丰富字段降级**：重复键意味着观测索引不可靠，无法保证“一行推荐指向唯一一条底层观测”，故直接升格为整体阻断，绝不降级续跑（不含覆盖/任选）。
- **不重新验证推荐资格、不重跑 `recommendation_filter`**。
- 必需字段缺失按 §7.3「未提供」呈现，不算失败（不属错误策略）。

---

## 12. 新脚本接口草案（独立展示层，不落本阶段实现）

**建议文件名：`scripts/render_m4_s3_current.py`**（独立 new script，非冻结脚本）。

```
用法:
  python scripts/render_m4_s3_current.py --archive <delivery_archive_dir>
                                         [--out <output_dir>]
                                         [--program-limit <N>]    # 默认 120
```

- **输入参数**：`--archive`（必选，指定含 delivery_id 的归档目录）；可选 `--out`（输出目录，默认 `M4_S5_S2_rendered/<delivery_id>/`）、`--program-limit`（清单摘要 program 截断阈值，默认 120）。
- **`delivery_id` 绑定**：从 `--archive` 目录名取得；输出头部记录该 delivery_id；若 manifest 含 `delivery_id` 则校验与目录名一致（§10.3）。
- **无 `--today`**：首版**不提供 `--today`**。渲染器不重新计算推荐窗口、不改变原始推荐结果；日期相关信息仅按 §10.3 原样展示 manifest 已有内容。
- **无条件读取丰富字段**：**没有 `--with-rich` 分支**。渲染器**默认读取**归档 NDJSON 补丰富字段（票价/厅/指挥/独奏/来源页面）；丰富字段不可用时按 §11.2 降级，而非靠开启/关闭开关。
- **读取文件**：`m4_s3_manifest.json`、`m4_s3_recommendations.csv`、`inputs/*.ndjson`。
- **一致性检查**：先按 §11.3 校验 NDJSON `type=="event"` 总数 == manifest `counts.observations`、观测索引 `obs_id` 唯一，再做逐行匹配。**`obs_id` 任一重复即整体阻断**：不覆盖、不任选、不继续生成清单。
- **数据匹配**：以 CSV `latest_obs_id` 为键 → 定位归档 NDJSON 观测（过滤 `type=="event"`）；校验 `event_id` 一致后读 `event_json` 丰富字段。不重算、不合并、不推断（§4/§5/§9）。
- **输出**：UTF-8 Markdown 清单（§7–10），输出到归档外。
- **错误行为**：按 §11（两级错误策略）。外层 NDJSON 无法解析或无法完成观测计数 → 整体阻断（§11.1）；外层记录有效、仅单条 `event_json` 缺失/不可用 → 丰富字段降级（§11.2）；重复 `obs_id` → 整体阻断**不降级**（§11.3）。
- **是否新增测试**：设计阶段建议新增**纯函数级只读测试**（独立 `tests/test_render_m4_s3_current.py`），只测解析/匹配/格式化，不碰冻结对象、不跑网络/发布/消费。是否新增测试及其范围在 S2 实现时确认（本阶段不创建）。
- **依赖关系**：仅依赖 `csv`/`json`/`argparse`/`pathlib` 标准库 + 读取既有归档；**不 import** `publish_m4_s3_current`/`read_m4_s3_current`/`recommendation_filter`/`sqlite_store`（避免任何被冻结链拖累），也不修改它们。

---

## 13. 预计新增文件和测试范围

**新增（实现阶段，非本阶段创建）：**
- `scripts/render_m4_s3_current.py`（独立只读渲染脚本）
- `tests/test_render_m4_s3_current.py`（纯函数级只读测试）
- 输出目录 `M4_S5_S2_rendered/<delivery_id>/…`（渲染产物，归档外）

**不改动（冻结/既有，一律只读）：**
- Frozen Core 7、`models/event.py`、`run_m4_s3_recommendations.py`、`publish_m4_s3_current.py`、`read_m4_s3_current.py`、`recommendation_filter.py`、`sqlite_store.py`、既有测试/夹具、M4-S5-S1 隔离根（含真实归档）、Notion。

**测试范围（建议，S2 确认）**：
- 解析：跳过 run_header/run_meta、正确统计 410 obs。
- **一致性检查（§11.3）**：NDJSON `type=="event"` 总数 == manifest `counts.observations`（通过/不匹配两态）；**观测计数失败 / 重复 `obs_id` → 整体阻断**（任意重复即阻断，不覆盖、不任选、不继续生成清单）。
- 匹配：latest_obs_id → 观测，event_id 一致（复用本真实归档 32 行作夹具）。
- 多 observation：同一 F-id 跨 run 时以 latest_obs_id 为准（不取旧）。
- 格式化：`ticket_label` 原样、可选字段「未提供」、program 截断、来源 URL 标「来源页面」。
- 错误：manifest 非 PASS / CSV 缺列 / **外层 NDJSON 无法解析或无法完成观测计数** / **重复 obs_id** → 非零退出（整体阻断）；**外层记录有效、仅单条 `event_json` 缺失/不可用** / latest_obs_id 无法定位 → 降级（丰富字段不可用，保留 CSV 字段继续）；不匹配记录的丰富字段不展示到该行。
- delivery_id 绑定：目录名 → 头部 delivery_id；manifest 含 delivery_id 时与目录名一致校验。

---

## 14. 冻结对象保护清单

| 对象 | 处置 |
|---|---|
| `models/event.py` | 只读；展示读取其 schema 字段（含 source_url/ticket_price/venue_hall/conductor/soloists），不改 |
| `pipeline/{dedup,identity,event_diff,event_lifecycle,quality_flags,validate}.py` | 只读；渲染脚本不 import、不调用 |
| `scripts/run_m4_s3_recommendations.py` | 只读；不重算推荐 |
| `scripts/publish_m4_s3_current.py` | 只读；渲染不触发布 |
| `scripts/read_m4_s3_current.py` | 只读；渲染不依赖其 19 列契约之外的变更（CSV 19 列契约保持） |
| `pipeline/recommendation_filter.py` | 只读；票务标签/可售直接采用 CSV，不重算 |
| `pipeline/sqlite_store.py` | 只读；渲染不读写 SQLite（方案 A 用归档 NDJSON） |
| 推荐 CSV 19 列 / manifest 契约 | 不扩展、不修改 |
| M4-S5-S1 真实发布归档及消费结果 | 保留、只读、不清理 |

---

## 15. 未解决问题及风险

1. **`latest_obs_id` 作为契约的稳定性**：目前 CSV 含 `latest_obs_id` 列。若未来消费 CSV 列有变（如去掉 `latest_obs_id`），方案 A 依赖的键会失效——S2 实现时以当前 19 列契约为准，并保留对该列的校验。
2. **NDJSON 元数据行过滤规则**：依赖 `type=="event"` 判定观测。当前 5 文件结构一致（各 1 run_header + 1 run_meta）；实现时需对未知 `type` 行做防御（跳过），避免计数/索引错位。
3. **跨源重复的「可能是同场」提示口径**：是否/如何呈现非确定性提示待负责人定；首版只展示来源、不合并。
4. **缺失字段措辞**：`未提供` vs 隐藏；SZSO 无票价/厅、performers 空的呈现细节在实现确认。
5. **`event_status`（取消/延期）**：底层有、CSV 未投影；**首版不展示 `event_status`**（本设计明确边界，不再列为待定）。
6. **输出目录位置**：`M4_S5_S2_rendered/<delivery_id>/` 为建议；是否接受另定。
7. **GBK**：输出**只落盘 UTF-8 Markdown** 即可规避（`encoding="utf-8"`，无需 `PYTHONUTF8=1`）；首版无终端文本模式，故无 GBK stdout 打印面。
8. **风险（低）**：某 future 归档若 NDJSON 与 CSV 同次构造但 `latest_obs_id` 指向的观测在归档 NDJSON 中缺失（理论异常）→ 触发 §11 降级/停止，不猜测。
9. **唯一性外推**：32/32 仅证明**本次真实归档**可靠；实现时按「同类归档均应由冻结 publish 同次构造」成立，但保留守卫逻辑（§11），不强设「每次必全过」结论。

---

## 16. 明确结论

**`READY_FOR_EXECUTION`**

**推荐数据源：方案 A（该 delivery_id 归档内 `inputs/` NDJSON + 归档 CSV + manifest）。**

**四项负责人审查意见已修订（使文档达到可直接执行状态）：**
1. **错误处理两级化**（§11）：整体阻断错误（manifest/CSV/归档路径/delivery_id/必需输入不可用，**及外层 NDJSON 无法解析或无法完成观测计数** → 报错+非零退出+不产清单）与丰富字段降级错误（**仅当外层记录有效、但单条 `event_json` 缺失/不可用**或 latest_obs_id 无法定位 / event_id 不一致 → 保留 CSV 字段继续、明确标记不可用、记录原因、不猜测/不取第一条/不回退 SQLite/不上行不匹配字段）。
2. **两项最小一致性检查**（§11.3）：NDJSON `type=="event"` 总数 == `manifest.counts.observations`（计数失败即整体阻断）；观测索引 **`obs_id` 若存在任一线重复 → 整体阻断，不允许覆盖、任选或继续生成清单**——仅限归档完整性/索引可靠性，不扩展为通用防御。
3. **delivery_id 绑定规则**（§10.3、§12）：`--archive` 定归档目录 → 从目录名取 delivery_id → 输出头部记录；manifest 含 delivery_id 则须与目录名一致；manifest 不含则不改契约、不补字段（实测当前 manifest 无该字段）。
4. **删除 `--today`**（§12、§10.3）：首版不提供；manifest 有日期信息原样展示、没有则不展示；渲染器不重算推荐窗口、不改变推荐结果。

**CSV 与底层记录匹配是否有实际证据：有（强证据）。**
- `latest_obs_id`（`<run_id>:<seq>`）→ 唯一 NDJSON 文件 + 唯一观测，**32/32 全部命中**；
- `event_id` 逐条一致（32/32）；丰富字段 vs 联合验证 SQLite **0 差异**；
- 面对 28 个「同一 F-id 跨两 run」的多 observation 场景，`latest_obs_id` 正确指向最新观测（无取旧记录风险），seq 每 run 内唯一。
- 结论：方案 A 与推荐 CSV 的对应关系**已实证建立**，可安全作为渲染脚本数据源，不依赖任何外部联合验证 SQLite。

**尚未解决问题：** §15 所列（契约稳定性守卫、跨源提示口径、缺失措辞、输出位置等）——均为**设计细化项，非阻塞**，S2 实现时确认即可。

**本次实际检查的文件/证据：**
- 真实归档：`m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261117-203108-778093/`（manifest、CSV、`inputs/` 5 份 NDJSON）
- 只读核对：`.m4_s3_s4_joint_validation_20261117/joint_validation.sqlite`（仅作交叉验证）
- 冻结源码：`run_m4_s3_recommendations.py`、`read_m4_s3_current.py`、`recommendation_filter.py`、`sqlite_store.py`、`models/event.py`、`V13_FREEZE_MANIFEST.md`

**声明：本次未修改任何代码、测试、数据库、冻结对象、隔离根或 Notion；未创建脚本/测试；未运行真实发布/消费/采集；未启动 S2。** 本设计仅交付，等待负责人独立审查后决定是否授权实现。
