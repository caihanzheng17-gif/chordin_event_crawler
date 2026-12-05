# M5-S2-S1-S0 — 只读同场提示（可能是同场）设计确认

**任务性质：** 只读设计，不实施
**设计日期：** 2026-11-21
**工程根：** `<HOME>\Documents\Chordins\chordin_event_crawler`
**依据：** M5-S2-S0 只读验证（候选发现能力已实证）+ 现有 `candidate_index` / `bridge_candidate` / `candidate_export` / `export_candidates.py` / 冻结渲染器 `render_m4_s3_current.py` + 真实联合验证数据只读复核。

> **只读承诺：** 未修改任何代码 / 测试 / 配置 / 数据 / 冻结记录 / Notion；未启 Runtime、未采集；未新增自动合并机制 / 身份层 / 通用数据层 / SHA / 哈希 / 指纹等审计指标。所有设计结论以磁盘真实数据与代码证据为依据；证据不足处如实标注，不补造。

---

## 零、结论（三选一）

**`READY_WITH_CONCERNS`**

- **READY**：最小可行方案 = **独立只读「同场提示」报告脚本（方案 C）**，零触碰冻结对象、零改动 M5-S1 22 列契约、零新增数据层；候选发现→提示映射可由 F-id（event_id）在现有机制上直接完成；已知正例（海之/布鲁克纳，均 INCLUDED）能被提示命中。
- **CONCERNS（需在实施/验收中处理，不阻塞设计成立）：**
  1. **候选判定的版本敏感性**：海之交响/布鲁克纳对 `PROBABLE_DUPLICATE` 的判定**依赖 szyyt 观测版本**——S3（program=None）判 PROBABLE，S6（latest、program 与 SZSO 文本冲突）判 UNIQUE（详见 §2.2）。提示报告必须说明其计算观测层；否则同一事件可能时有时无。
  2. **负例证据不足**：当前推荐数据内无可确证「同 slot 但不同演出」的负例；dedup 的 UNIQUE 又被证明可能是假阴性（S6 一例）——**不得以 UNIQUE 充当负例**。负例验证需另立（V1.7-B3 人工确证不同 + 单测 + 待补充真实验证）。
  3. Khatia 正例仅 fixture 级（不在当前推荐输出），只能验证 bridge「机制能力」，不能作为「当前推荐提示显示」的验收正例。

---

## 一、最小可行方案 + 方案对比（任务 §三.2 → Q1）

### 方案对比

| | A：推荐产物加只读提示字段 | B：冻结渲染器加提示 | C：独立只读提示报告（**选**） |
|---|---|---|---|
| 需改文件 | `run_m4_s3_recommendations.py`（M4-S3）+ 或再触及冻结消费者/冻结测试 | `render_m4_s3_current.py`（**FROZEN**） | **仅新增脚本**（如 `scripts/hint_m4_s3_current.py`）+ 新增测试 |
| 是否触冻结对象 | 是（M4-S3 接受链；改列再触 M5-S1 契约 + 冻结测试 `CSV_COLS`） | **是（冻结渲染器本身）** | **否（复用现有只读机制）** |
| 影响 M5-S1 22 列契约 | **违反（除非单独授权）** | 不影响 CSV | **不影响** |
| 新增数据结构/身份层 | 隐含每行嵌候选/关联列 | 渲染内嵌计算 | **否**（复用 `CandidateIndex/BridgedCandidateIndex/candidate_export`，仅报告期 join） |
| 维护成本 | 高（重开契约+冻结测试） | 中（污染冻结渲染器） | **最低（纯增量、隔离）** |

### 最小可行方案（方案 C）

**新增一个独立只读脚本** `scripts/hint_m4_s3_current.py`（及其测试），职责 = 输入一个已发布 M4-S3 delivery 归档，输出一份分离的「可能是同场」提示报告（Markdown/JSON 二选一，默认 Markdown）。它：

- 不修改、不覆盖、不重写归档内任何文件（纯读归档 `m4_s3_recommendations.csv` + `inputs/*.ndjson`）。
- 复用现有 `bridge_candidate.index_runs_with_bridge`（**已只读、已验证、已测试**）在归档 `inputs/*.ndjson` 上计算候选，不重实现。
- 复用 `candidate_export` 的确定性渲染思路（JSON 形态），不新建身份/数据层。
- 不 import / 不调用冻结消费者 / 冻结渲染器 / 发布器；不重算推荐资格；不触碰 SQLite、NDJSON、Notion。

**它「把已发现的候选以只读不合并方式接入产品呈现」，但完全隔离于冻结产物与 22 列契约。**

---

## 二、候选与推荐记录的对应关系（任务 §三.1 → Q3）

### 2.1 现有候选输出结构（只读）

- `candidate_index.CandidatePair`：`obs_a / obs_b / reason(EXACT_MATCH|PROBABLE_DUPLICATE) / id / of_id / matched`，`merged=False`、`confirmed=False`。
- `bridge_candidate` 追加 `BRIDGE_ARTIST_ALIAS`，附 `bridge_evidence`（per-side alias / script / bilingual）。
- `candidate_export.render_candidate_index` 已将其渲染为确定性 JSON（`candidates` 按 obs_id 对、`reason`、`merged=false`、`confirmed=false`、`bridge_evidence`）。
- **候选以 `obs_id` 对为原子**；每个 `Observation` 携 `event_json.event_id`（F-id）。

### 2.2 关键实证：必须用 event_id（F-id）而非 obs_id 做映射

真实联合验证数据：
- 推荐 CSV 中 szzyyt「海之交响」行：`event_id=da6012180f3dde8e`、`latest_obs_id=fee84db6…:2`（=S6）。
- 同一事件还有 S3 观测 `e52edf8d…:4`，**与 S6 共享同一 `event_id=da6012180f3dde8e`**。
- `candidate_index` 判定的 `PROBABLE_DUPLICATE` 候选对涉及**S3 obs**（SZSO『海之交响』↔ SZYYT-S3『…海之交响』，S3 program=None 时经 performers 佐证成立）。
- 若按 `candidate.obs == row.latest_obs_id` 精确 join，则因候选侧是 S3、而推荐行 latest 是 S6 → **漏匹配**。

**因此映射必须按 F-id（event_id）**：候选两侧经 `obs.event_json.event_id` 归到 F-id，再与推荐 CSV 的 `event_id` 列 join。同一事件多观测（S3/S6）天然归并到同一 F-id，稳健且去重。

### 2.3 映射规则（方案 C 内）

1. 读推荐 CSV 行（含 `event_id`、`source`、`event_name`、`event_date`、`recommendation_status` 等）。
2. 对归档 `inputs/*.ndjson` 跑 `index_runs_with_bridge` 得候选。
3. 对每个候选对 `(obs_a, obs_b)`：取两侧 `event_id_a/event_id_b` 与 `source_a/source_b`。
4. **只处理跨来源候选**（`source_a != source_b`，本阶段目标为「跨来源可能同场」；同源 EXACT/PROBABLE 属「同一事件被观测两次」，非跨源重复，不进提示）。
5. 在推荐 CSV 中查 `event_id_a`、`event_id_b` 对应的行：
   - **两侧都在**：输出一条「可能同场」提示，链接两行（含两侧 event_name / source / 日期 / 推荐状态）。→ 海之交响/SZSO+海之交响/SZYYT、布鲁克纳同理，二者均 INCLUDED，恰为目标用例。
   - **仅一侧在**：在该行旁注「可能与其他来源记录同场（该记录不在当前推荐中）」。
   - **两侧都不在**：跳过（本报告聚焦推荐呈现）。
6. **去重**：候选按 `(obs_a,obs_b)` 已在索引内唯一；映射到推荐后按**去重后的 `(event_id_a, event_id_b, source_a, source_b)` 折叠**，S3/S6 多观测不产生重复提示。
7. 保留候选类型（`reason`）与证据（`bridge_evidence`，尤其 BRIDGE 的别名/脚本）。

> 边界：不引入新身份层/新数据结构。映射只是「候选 obs → F-id → 推荐 CSV event_id」的呈现期 join，全部复用现有只读层。

---

## 三、提示展示位置与类型、不确定性语义（任务 §三.2/.4 → Q2/Q4）

### 3.1 放置：独立提示报告（方案 C 输出）

生成一份**独立的** `same_event_hints.md`（或 `.json`）于**归档之外**（如 `M4_S5_S2_rendered/<delivery_id>/` 并列的 `M4_S3_HINTS/<delivery_id>/`），不改推荐 CSV、不改冻结渲染器输出、不断言进入推荐产物。报告头部注明「候选 = 提示非确认，`merged=false`」。

### 3.2 提示语义（不确定性，绝不写成「重复/已合并/已确认同场」）

| reason | 显示文案（不确定性） | 说明 |
|---|---|---|
| `PROBABLE_DUPLICATE` | `可能是同场（同日期/时间/场馆等来源证据）` | 候选非确认；来源报告同 slot + 佐证 |
| `BRIDGE_ARTIST_ALIAS` | `跨语言艺人别名候选（请人工核验）` | 保留 `bridge_evidence`（别名/脚本/双语）；**不得等同同场确认** |
| `EXACT_MATCH` | `精确身份匹配`（沿用语义） | 当前跨源 EXACT=0，基本不触发；保留语义 |

统一约束：
- 提示文案一律带「可能/候选/待核验」等不确定性词。
- 不输出「重复演出」「已合并」「已确认同场」。
- `merged/confirmed` 恒 false（模型已强制），报告同样如实呈现。
- BRIDGE 提示必须在证据里展示两侧命中别名及其语言脚本，供人工审计。

---

## 四、已知正例与负例（任务 §三.3 → Q5）

### 4.1 正例

| 正例 | 机制 | 是否在推荐 CSV | 本方案能否命中 |
|---|---|---|---|
| SZSO↔SZYYT「海之交响」2026-11-27 | PROBABLE_DUPLICATE（经 S3 观测 + performers 佐证） | ✅ 两侧均 INCLUDED | ✅ 能（F-id 映射到两行，输出跨行提示） |
| SZSO↔SZYYT「布鲁克纳的浪漫」2026-12-11 | PROBABLE_DUPLICATE（同上） | ✅ 两侧均 INCLUDED | ✅ 能 |
| SZSO↔SZYYT「拉赫林的疯狂一日」2027-01-09 | PROBABLE_DUPLICATE | ✅ 推荐 CSV 有（OUTSIDE_WINDOW） | ✅ 能（附 OUTSIDE_WINDOW 状态） |
| Wu↔Xinghai Khatia 广州 2026-11-12 | BRIDGE_ARTIST_ALIAS（既有离线测试实证） | **不在当前推荐输出**（Wu/Xinghai 非本 5 源集） | ⚠️ 仅验证 bridge 机制能力；**不能作为「当前推荐提示显示」验收正例** |

**正例结论**：海之/布鲁克纳（推荐内、INCLUDED）足以验收「已知正例能显示提示」；Khatia 作机制级正例，如实标注其不在当前推荐呈现。

### 4.2 负例（如实：**不足**）

- 当前 5 源推荐数据内**没有可确证「同 slot 却不同演出」的负例**：乐游事件多在上海市、深 sources 在深圳市 → 跨城 slot 不同；深 sources 内部无同日期同场馆的不同演出可作负例。
- **不得把 dedup 的 UNIQUE 当负例**：实证 SZYYT-S6 对海之交响判 UNIQUE 是**假阴性**（同真实事件），把它当「确证不同」会引入错误。
- V1.7-B3 的 `VERIFIED_DIFFERENT`（D1 GSO↔SZYHT 不同城；D3 乐游布达佩斯电影 ≠ 节日口琴等）来自更早快照的**人工跨源盘点**，非本推荐快照内的可执行负例；只能作为机制层「不误报」的参考，不构成当前数据负例。

**负例结论（必须如实报告）**：负例验证**不充分**，本设计的验收**不能声称**「对确证不同的事件绝不误报」；只能以（a）候选机制单测对明确不同事件不产出候选、（b）待后续补充真实同 slot 不同演出数据，来分步补足。这是 `READY_WITH_CONCERNS` 的主因之一。

---

## 五、具体涉及文件与冻结边界（任务 Q2）

| 文件 | 方案 C 动作 | 冻结 |
|---|---|---|
| `scripts/hint_m4_s3_current.py`（新增） | 新增只读提示报告脚本 | 新文件（未冻结） |
| 对应测试（新增） | 新增 | 新文件 |
| `scripts/export_candidates.py` | **不改**（作参考范本） | 未冻结 |
| `pipeline/candidate_index / bridge_candidate / candidate_export` | **不改**，仅复用 | 未冻结（只读机制） |
| `run_m4_s3_recommendations.py` / CSV | **不改** | M5-S1 22 列契约保持 |
| `render_m4_s3_current.py`（FROZEN） | **不改** | 冻结，避开 |
| `read_m4_s3_current.py` + `test_…_read_current.py`（FROZEN） | **不改** | 冻结，避开 |
| Event Schema / Frozen Core / Notion / 数据 / Runtime | **不改** | — |

**冻结边界**：方案 C **不触发任何冻结接口修改**（不 import 冻结消费者/渲染器，不改其 REQUIRED_COLUMNS / CSV_COLS / 22 列契约）。

---

## 六、是否值得进入 M5-S2-S1-S1 实施 + 最小建议（任务 Q6）

**值得，但实施/验收须把上述 CONCERNS 作为显式范围与验收项。**

**M5-S2-S1-S1 最小实施范围（建议）：**
1. 新增 `scripts/hint_m4_s3_current.py`：输入 delivery 归档 → 输出独立 `same_event_hints.md`（含 reason + 不确定性文案 + 两侧事件信息 + bridge 证据）。
2. 新增测试（用真实归档或合成归档）：
   - 正例：海之/布鲁克纳 两 INCLUDED 行产生跨行提示且 `event_id` 不变、推荐行数/状态不变、无合并。
   - 去重：S3/S6 多观测不产生重复提示。
   - 边界：一侧不在推荐 → 单侧注记；两侧都不在 → 跳过；跨来源仅（不处理同源重复两次）。
   - 不误报（**机制层单测**）：明确不同的事件（不同 slot / 冲突 performers / program）不产出提示。
3. **验收条件**：已知正例有提示；`event_id`、推荐行数、推荐状态、`cross_source_fid_groups` 全部不变；无自动合并；负例不足处如实写入验收记录为「验证限制」，不谎报「零误报」。

**可选后续（另立项）**：负例补足需要用「确证不同但同 slot」的真实数据构造可执行验证集；以及决定是否把「可能的同场」提示并入主展示（那将触及冻结渲染器，需单独授权，不在本方案内）。

---

## 七、验证限制（如实声明）

- 海之/布鲁克纳的 PROBABLE 判定对 szyyt 观测版本敏感（S3/S6 结论相反），提示报告必须声明其计算观测层（建议：对**全部归档观测**计算，与 `candidate_index` 一致；并说明某些事件可能因最新观测的 program 冲突而缺失提示——这是行为事实，不是缺陷掩盖）。
- Khatia 正例不在当前推荐输出，仅作机制级验证。
- 负例不足，不承诺「零误报」。
- 未运行 Runtime / 未采集 / 未修改任何文件。
