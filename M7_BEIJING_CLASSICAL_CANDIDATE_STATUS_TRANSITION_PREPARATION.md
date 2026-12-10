# M7_BEIJING_CLASSICAL_CANDIDATE_STATUS_TRANSITION_PREPARATION

**任务类型**：只读 / 隔离模拟 —— 为三条 `CONFIRMED_CLASSICAL` 北京候选准备最小正式状态变更方案
**执行者**：独立准备（在 DP 的 `M7_BEIJING_CLASSICAL_CANDIDATE_EVIDENCE_REVIEW` 证据之上）
**正式基线**：`20261204-161151-474484`
**live today**：2026-12-04（窗口 2026-12-04 → 2027-01-03，含两端）

---

## 最终状态：`PREPARATION_COMPLETE`

三条候选的证据缺口、最小字段变更、推荐影响、验证要求与执行建议均已核实；**未修改任何正式数据库、Observation/Event、代码、Frozen Core、推荐闸门、`music_scope`、`current_run.json`；未执行重采集/发布；未编辑 Notion。**

---

## 0. 本次核验方法（只读）

- **正式基线核对**：用 `20261204-161151-474484/inputs/` 的全部 12 个输入 NDJSON，经共享 `sqlite_store.rebuild()` 在**隔离临时 SQLite** 中重建投影。重建结果与 manifest 完全一致（12 runs / 638 observations / 578 events / 102 recommendable / 53 INCLUDED / 49 OUTSIDE_WINDOW / 14 on_sale / cross_source_fid_groups=7 / run_id_conflicts={}），证明下列读数是该正式基线的可信投影。
- **候选逐条**从 `events` 投影读取 `event_json` 原始字段（`data_status` / `music_scope` / `program` / `performers` / `ticket_status` / `ticket_price` / `source_url` / `event_status` 等），并复核源 NDJSON 原文件。
- **推荐影响**：在隔离副本上对三条候选做"仅两字段 CAS"模拟（`music_scope=None→CLASSICAL` + `data_status=NEEDS_CHECK→VERIFIED`），重跑整套 M4-S3 推荐，得到受控的 Delta（见 §3）。
- **跨源**：复用 `run_m4_s2_read_path.inspect_inputs` 枚举 F-id 跨源组，确认三条候选不在任何多源组。
- **模型/规则字段语义**：核对 `models/event.py` 枚举、`pipeline/validate.py`、`pipeline/classify.py`、`pipeline/recommend.py`、`pipeline/recommendation_filter.py`、`sqlite_store.py`、`audit_log.py`，确认字段值与推导路径（见 §2）。

> 说明：本任务只做"变更是否合法 + 影响是多少 + 如何执行"的准备，**不落任何变更**。落库/发布须经正式授权并另行执行。

---

## 1. 三条候选在正式基线中的当前状态

均为 `data_status=NEEDS_CHECK`、`music_scope=None`、`program=None`、`performers=None`、`event_status=NORMAL`，因此 `is_recommendable=0`（不入推荐）。这也是本次要消除的证据缺口。

### 1.1 BMH `0657d77ad1d46068` —— 凯旋之夜（北京音乐厅 12-31 22:30）

| 字段 | 值 |
|---|---|
| event_id | `0657d77ad1d46068` |
| source | 北京音乐厅 |
| event_name | “音乐嘉年华”·迎钟声·《凯旋之夜》北京音乐厅新年音乐会 |
| event_date / start_time | 2026-12-31 / 22:30 |
| city / venue / venue_hall | 北京 / 北京音乐厅 / None |
| music_scope | **None** |
| data_status | **NEEDS_CHECK** |
| program / performers | None / None |
| ticket_status / ticket_price | **ON_SALE** / `¥180–2027` |
| source_url | **空 `""`**（旧缺陷，见 §4） |
| event_status | NORMAL |

### 1.2 BMH `81e69f3fcae92663` —— 拉德斯基进行时（北京音乐厅 12-31 19:30）

| 字段 | 值 |
|---|---|
| event_id | `81e69f3fcae92663` |
| source | 北京音乐厅 |
| event_name | “音乐嘉年华”·《拉德斯基进行时》北京音乐厅新年音乐会 |
| event_date / start_time | 2026-12-31 / 19:30 |
| city / venue / venue_hall | 北京 / 北京音乐厅 / None |
| music_scope | **None** |
| data_status | **NEEDS_CHECK** |
| program / performers | None / None |
| ticket_status / ticket_price | **ON_SALE** / `¥180–2027` |
| source_url | **空 `""`**（旧缺陷，见 §4） |
| event_status | NORMAL |

### 1.3 NCPA `4b72d73821e58a51` —— 辞旧迎新（国家大剧院 12-21 19:30·音乐厅）

| 字段 | 值 |
|---|---|
| event_id | `4b72d73821e58a51` |
| source | NCPA |
| event_name | “辞旧迎新”北京交响乐团音乐会 |
| event_date / start_time | 2026-12-21 / 19:30 |
| city / venue / venue_hall | 北京 / 国家大剧院 / **音乐厅** |
| music_scope | **None** |
| data_status | **NEEDS_CHECK** |
| program / performers | None / None |
| ticket_status / ticket_price | **UNKNOWN** / **None** |
| source_url | `https://www.chncpa.org/ycgp_220/`（栏目级，非逐场） |
| event_status | NORMAL |

> 排除候选 `c9b8146e999c82c4`（Philharmonix）确认保持现状：`NEEDS_CHECK` / `None` / 不入推荐，符合任务要求（不做任何状态调整）。其对手证据见 DP 报告 `MIXED_OR_AMBIGUOUS`。

---

## 2. 最小变更：字段语义与合法性核对

### 2.1 字段允许值（模型核对）

`models/event.py`：
- `DataStatus.ALL = {VERIFIED, NEEDS_CHECK, ARCHIVED, REJECTED}` → **`VERIFIED` 是合法值**。
- `MusicScope.ALL = {CLASSICAL, MIXED, NON_CLASSICAL}`，`music_scope` 可为 `None`（未定） → **`CLASSICAL` 是合法值**（注意：**没有 `None` 之外的"自动/未审核"占位**；`None` 即是"未定"。）。

### 2.2 推导路径确认（为什么现在是 NEEDS_CHECK/None）

`pipeline/build_event.py` → `classify()`（规则分类器，仅看 program / performer / title 文本）→ `validate()`：
- 三条的源批次**未产出 program / performers 文本**（均为 None），且标题（凯旋之夜 / 拉德斯基进行时 / 辞旧迎新）不含分类器 `CLASSICAL_COMPOSERS` / `CLASSICAL_FORM_WORDS` / `CLASSICAL_INSTRUMENTS` 任何信号 → `classify()` 返回 `None`（按规格"不确定 不要猜"）。
- `validate()`：`music_scope not in MusicScope.ALL`（即 `None`）→ `data_status=NEEDS_CHECK`。

所以当前状态是**证据缺失（无节目文本）**的自然结果，不是字段值非法。DP 的一手官方节目单证据补足了这一缺口的定性；但该证据**不通过现有 `classify()` 词表自动触发**（节目为列表页/详情页 API 文本，未回灌 program 字段），因此**必须经受控干预把这两字段置为该证据已证实的值**。

### 2.3 最小字段变更清单（两字段，原子、一致）

目标状态（仅改两字段，其余全保留）：

| event_id | 变更前 | 变更后 |
|---|---|---|
| `music_scope` | `None` | **`CLASSICAL`** |
| `data_status` | `NEEDS_CHECK` | **`VERIFIED`** |

**一致性要求（关键）**：`validate()` 的规则是"`music_scope ∈ ALL` 且 `REQUIRED_FOR_VERIFIED = {event_date, start_time, city, venue, event_name, music_scope}` 全部 present → `VERIFIED`；否则 `NEEDS_CHECK`"。三条的必需字段（日期/时间/城市/场馆/名称/scope）全部 present，因此：
- **只设 `music_scope=CLASSICAL`，`data_status` 就该随推导为 `VERIFIED`**；
- 反之**只设 `data_status=VERIFIED` 而 `music_scope=None` 是矛盾态**（`is_recommendable` 仍为 False，且与 validate 规则相悖）。

故**两字段必须同批同值（CLASSICAL + VERIFIED）**，任何"只改其一"都不产生推荐效果，也不符合模型一致性。建议提交单一原子变更，避免瞬时中间态。

**不得修改**（任务 §2 顶部与 §5 红线）：event_id / F-id / P-id、event_date、start_time、city、venue、venue_hall、ticket_status、ticket_price、source_url、event_status、performers、program、snapshot_hash 语义、以及任何无关质量标记。本次变更**不动 source_url**（其更新属另一线 DP BMH re-delivery，见 §4）。

### 2.4 现有机制

- 该两字段由 `build_event()` 在采集时推导，投影层 `sqlite_store` 的 `_obs_query_columns` / `_derive_recommendable` **直接信任 NDJSON 中存储的 event_json 值**（`audit_log.replay()` 原样返回 event_json，不重跑 classify/validate，`recommend.is_recommendable` 直接读存储的 `data_status`/`music_scope`）。
- 因此可通过**派生修正副本 NDJSON + 冻结 publish 接缝**完成受控状态变更，与既有 M6 NCPA source_url 一次性修复驱动的模式一致（见 §5）。

---

## 3. 推荐影响（隔离模拟验证）

隔离副本上把三条候选置为 `CLASSICAL`+`VERIFIED` 后重跑整套 M4-S3 推荐（today=2026-12-04）。基线重建与正式 manifest 完全一致，故 Delta 可信：

| 指标 | 基线 | 模拟后 | Δ |
|---|---|---|---|
| recommendable_rows | 102 | **105** | **+3** |
| INCLUDED（窗口内） | 53 | **56** | **+3** |
| OUTSIDE_WINDOW | 49 | 49 | 0 |
| on_sale_subset（INCLUDED 且可售） | 14 | **16** | **+2** |
| cross_source_fid_groups | 7 | 7 | 0 |

三条候选在新投影中的推荐状态：

| event_id | 推荐状态 | ticket_label | ticket_saleable |
|---|---|---|---|
| 0657d77a（BMH 12-31 22:30） | **INCLUDED** | 来源报告可售（ON_SALE） | **True** |
| 81e69f3f（BMH 12-31 19:30） | **INCLUDED** | 来源报告可售（ON_SALE） | **True** |
| 4b72d738（NCPA 12-21） | **INCLUDED** | 票务未知（UNKNOWN） | False |

要点：
- **3 条全部落在窗口内**（12-31、12-21 ≤ 2027-01-03），均进 INCLUDED，无一 OUTSIDE_WINDOW。
- **票态桁架不推断**：BMH 两条 ON_SALE 故计入 on-sale 子集（+2）；NCPA 一条 UNKNOWN 按产品规则标注"票务未知"、不入 on-sale 子集（+0）。未对任一字段的价格/在售做任何推断。
- **跨源展示重复（无）**：三条各仅存在于单一源 NDJSON，`inspect_inputs` 确认它们不在任何多源 F-id 组；且对 2026-12-21 与 12-31 的北京投影逐条枚举，**当日无其他场馆/源的同类场次**（NCPA 12-21 仅此一条，北京音乐厅 12-31 两条同日期但 start_time 19:30/22:30 可严格区分）。故升级后**不会**产生跨源展示折叠/重复。
- **无跨界闸门拦截**：`recommendation_filter._evaluate_crossover` 仅对 `CROSSOVER_ARTISTS` 命中触发；三条标题/节目均无跨界艺人命中 → 直接 INCLUDED，无 NEEDS_REVIEW / CROSSOVER_REVIEW。NCPA `4b72d738` 与任何来源**不自动合并**（遵守任务约束）。

---

## 4. 与 BMH re-delivery（DP `c165c5a8`）的关系

DP 正在独立执行北京音乐厅正式 re-delivery（`c165c5a8`），补 `source_url`（M7_BEIJING_MUSIC_HALL_FORMAL_RECAPTURE_PREPARATION）。本次只读核对其 `recapture_audit` 产物，确认与本任务影响：

- **`source_url` 正交更新**：该 recapture 为两条 BMH 候选补充了真实逐场 URL（`projectId=240870038&eventId=290868340` / `projectId=240947001&eventId=290841445`，与 DP 证据相符），**但保持 `music_scope=None` / `data_status=NEEDS_CHECK` 不变**。
- **event_id 稳定**：recapture 中两条的 `event_id`（`81e69f3fcae92663` / `0657d77ad1d46068`）与基线**完全一致**，故 `source_url` 加入不会改变 F-id / 身份。
- **两线方向不互相覆盖**：BMH re-delivery 只影响 BMH 两条的 `source_url` 列；本任务只影响三条的 `music_scope`+`data_status` 两字段（不含 source_url）。二者可在同一份输入流中并存而不冲突。
- **对三候选的统一影响**：
  - BMH 两条：re-delivery 把 source_url 从空补成真实 URL（正向）；本任务补 VERIFIED+CLASSICAL。二者叠加后，两条 BMH 候选成为"可推荐 + 可真 URL + ON_SALE"的完整记录。
  - NCPA 一条：不受 BMH re-delivery 影响，source_url 维持 `ycgp_220/`（栏目级），本任务只提升状态。
- **只读**：本次未读取/覆盖 DP 尚未完成的正式发布产物，未操作 `current_run.json`。

> 执行建议：正式 re-delivery 时把"DP recapture（补 source_url）+ 本任务状态提升（补 scope/status）"作为对 BMH 两条的**同一份派生输入**合入一次交付，避免两次指针切换 / 两次发布竞态（§5）。

---

## 5. 验证与回归要求（正式变更前的门禁）

建议正式变更遵循既有 M6 NCPA source_url 修复驱动的受控模式（**派生修正副本 + 冻结 `publish_m4_s3_current.publish(inputs, today)` 接缝**，零业务代码改动；原始 NDJSON 不可变）。正式执行前须满足：

1. **字段值合法**：三条 `music_scope=CLASSICAL`、`data_status=VERIFIED`，与 `validate()` 一致，`is_recommendable` 应为 1。
2. **仅两字段变更**：对修正副本与原文件做逐字段 diff，仅允许 `music_scope` / `data_status`（以及可选的、由 DP re-delivery 贡献的 BMH `source_url`）变化；event_id/日期/时间/场馆/票态/价格/event_status/program 等其余字段与基线 byte-一致。
3. **隔离投影回归**（一次性隔离 `--today=2026-12-04`）：runs=12、observations=638、events=578 不变；recommendable 102→105；INCLUDED 53→56；OUTSIDE_WINDOW 49 不变；on_sale 14→16；`cross_source_fid_groups=7` 不变；`run_id_conflicts={}`。除三条目标外，**0 非目标事件增删/状态改动**；无重复 F-id。
4. **跨源确认**：三条各属单一源，不在任何多源 F-id 组；2026-12-21 与 12-31 北京无他源同场 → 展示层无新增折叠/重复。**不触发任何自动合并**（NCPA `4b72d738` 不与其他源合并）。
5. **推荐闸门不受影响**：不修改 `recommend.py` / `recommendation_filter` / `classify` / `validate` / Event Schema / Frozen Core。
6. **全量回归**：既有测试套件保持全绿（基线 12-04 全量 12 均为既有 frozen/已知范围，若存在既有失败须为范围外既有项，不因本变更引入新失败）。
7. **发布接缝**：用冻结 `publish()` 生成新 delivery（新 delivery_id），原子更新 `current_run.json` 指针；**旧 delivery 与所有历史 NDJSON 均保留**（不可变归档）。
8. **审计/溯源**：保留派生副本及其变更行清单（如 `.m7_bj_status_transition_run_<ts>/`），确保变更可追溯、可复核、可回滚。

---

## 6. 正式变更的执行建议（供授权后执行，本次未执行）

1. **合并线**：建议把"BMH recapture（`c165c5a8` 补 source_url）+ 三条候选状态提升"作为**一份交付**执行（若 DP recapture 尚未正式发布），否则分两线各自 `publish()`，避免 source_url 与 scope/status 落在两个指针上不一致。
2. **改动范围（派生副本）**：
   - NCPA `4b72d73821e58a51`：`music_scope=None→CLASSICAL`，`data_status=NEEDS_CHECK→VERIFIED`。
   - BMH `81e69f3fcae92663` / `0657d77ad1d46068`：同上两字段；并由 DP recapture 贡献真实 `source_url`。
   - `c9b8146e999c82c4`（Philharmonix）：**不动**，保持 NEEDS_CHECK/None（不入古典推荐）。
3. **today**：正式发布 `local_today` 须用**发布当天 live today**（发布时若仍在 2026-12-04，则与本次一致；若后延，需 Δ 重算——12-31 两条在 2027-01-01 前仍窗口内，NCPA 12-21 在 2027-01-01 后滑出窗口转 OUTSIDE_WINDOW）。**窗口前移是总控授权事项**（与既有 M7 BMH 正式 re-delivery 同一授权框架）。
4. **产品/规则确认**：本任务完成的是证据+影响+机制的准备；**是否把 3 条纳入古典推荐属产品/规则层决策**（DP 报告 §4 已注明），须经授权后落库发布。
5. **指挥/独奏字段**：`4b72d738` 的指挥与独奏者姓名未在官方数据 API 暴露（DP 报告 §5）——**不影响本次古典定性/两字段变更**，可列为独立演出者字段补全项（延后）。

---

## 7. 结论

- **变更合法性**：核对模型枚举与 validate 推导后确认，`music_scope=CLASSICAL` + `data_status=VERIFIED` 两字段是合法、一致、最小的目标态；二者须同批原子设置。
- **推荐影响（隔离模拟实证）**：recommendable 102→105，INCLUDED 53→56（3 条全窗口内），OUTSIDE_WINDOW 49 不变，on_sale 14→16（仅 2 条 BMH ON_SALE）；**无跨源展示重复、无跨界闸门拦截、无自动合并**。
- **与 DP re-delivery**：正交、event_id 稳定、方向不冲突，建议合并为一份正式交付。
- **最终状态：`PREPARATION_COMPLETE`**（证据、最小变更、影响、验证、执行建议全部就绪）。

**本任务未做任何字段/数据/代码/指针变更，等待 ChatGPT 验收与正式变更授权。**
