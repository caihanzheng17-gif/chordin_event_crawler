# M7 Cross-Source Matching — 代码级独立审查报告

**审查阶段**: 第二轮 代码级独立审查（只读）
**日期**: 2026-11-26
**被审文件**:
1. `chordin_event_crawler/pipeline/cross_source_matching.py`
2. `scripts/build_cross_source_matches.py`
3. `chordin_event_crawler/tests/test_cross_source_matching.py`
**对照**: `M7_CROSS_SOURCE_MATCHING_IMPLEMENTATION_REPORT.md`

**严格限制遵守**: 本轮纯只读，未修改任何代码/测试/配置/数据/历史产物；未运行真实采集、真实双源匹配、publish；Frozen Core / Event Schema / dedup / identity 未改动。审查过程中的合成数据均为临时内存/`/tmp` 探针，已清理，未写入项目任何文件。

---

## 1. 审查结论

**结论**: PASS_WITH_CONCERNS（代码实现质量良好、边界正确，但存在 2 个已证实的行为风险与 1 个潜在唯一性隐患，建议在接入真实双源前处理）。

| 重点 | 结论 |
|---|---|
| 1. 缺失 start_time → 是否可能 SAME_EVENT | **是（已证实）** — 有真实风险 |
| 2. match_id 唯一性（3+ 源同场） | 3 源同场无碰撞（已证实）；但存在**潜在碰撞**（event_id 未按 source 限定） |
| 3. 多次采集折叠 + 最小 obs_id | **跨 run 折叠 + 非最新代表（已证实）** — 有真实风险 |
| 其余边界 | 全部正确（见 §3） |
| SHA-256 | 全部一致（见 §4） |

---

## 2. 三个重点问题的证据

### 2.1 缺失 start_time 的处理 —— 【已证实】可返回 SAME_EVENT

**证据（代码 `cross_source_matching.py:277-306` + 合成探针）**:

```python
lc, rc = _is_time_concrete(la.get("start_time")), _is_time_concrete(lb.get("start_time"))
if lc and rc and la.get("start_time").strip() != lb.get("start_time").strip():
    ... NOT_MATCHED  # 仅当双方都明确且不一致才阻断
```

当一侧 `start_time` 缺失（`None`/`待公布`）时，时间检查被整体跳过（中性）。随后只要 `event_date`/canonical venue/hall 一致且 `name_sim >= 0.8` 且无辅助冲突，即返回 **SAME_EVENT**。

**探针实测**（同日/同场馆/同厅/同名 `柴可夫斯基之夜`，右源 `start_time=None`）:
```
missing-time pair verdict = SAME_EVENT | name_sim = 1.0
evidence = ['same_date', 'same_venue', 'same_hall', 'name_sim=1.0000']   # 注意：无 same_time
```

**风险**（正是任务 §一.1 所指场景）：同一物理演出若一天有多场（如同「花样年华」01-01 的 14:30 与 19:30），一侧缺失时间时无法区分属于哪一场。现有实现直接把缺失时间的配对判为 SAME_EVENT，存在把「同节目不同场次」误配为同一场的风险。

**建议（最小必要修正候选）**: 将「任一侧 start_time 缺失（且另一侧明确）」的最高判定**限制为 POSSIBLE_MATCH**，只有**双侧 start_time 明确且一致**才允许升到 SAME_EVENT。即把缺失时间从「中性」改为「可佐证可阻断但不可确认」。⚠️ 此为建议，是否采纳需授权（见 §6）。

> 注：任务原话「缺失 start_time……单一 side 缺失时是否可能直接返回 SAME_EVENT」「判断是否应将缺失时间的匹配最高限制为 POSSIBLE_MATCH」——两者都已作出回应：**会返回**，建议**限制**。

---

### 2.2 match_id 唯一性 —— 【部分证实】

**2.2a 三源同场：无碰撞（已证实）**
`match_id = "cs:{}:{}".format(*sorted(filter(None, (a_eid, b_eid))))`。

**探针实测**（3 个 source SHOAC/SPO/SSO，同一物理演出，distinct event_ids `e-sh/e-sp/e-ss`）经完整 `compute()` 验证:
```
event_count: 3；match_count: 3
match_ids: ['cs:e-sh:e-sp', 'cs:e-sh:e-ss', 'cs:e-sp:e-ss']   # all unique
```
三种跨源配对各得唯一 `match_id`，**无碰撞**。任务要求的「三 sources 同一物理演出」场景通过。

**2.2b 潜在碰撞（已证实存在）**
`match_id` 直接由两个 `event_id` 字符串拼接，**未限定 source**。若两个**不同 source 配对**恰好引用**同一对 event_id 字符串**（各来源自生成 event_id，两个不同物理事件可能在两个不同源头重名/复用），则会得到相同 `match_id`。

**探针实测**:
```
pair(SHOAC-X, SPO-Y) match_id = cs:X:Y     # 同一物理事件
pair(SPO-X,   SSO-Y) match_id = cs:X:Y     # 不同物理事件
=> COLLISION = True
```
两对不同的 `(source-pair, event)` 得到相同 `match_id`。真实数据中：SHOAC event_id 为源码内部 16-hex（`ac22613a…`），SPO/SSO 各持自己的 id 空间；跨源 `event_id` 并非全局唯一。当前单源真实部署不会触发，但一旦多源接入且有 event_id 字符串复用，`match_id` 不再是可靠主键（记录仍可凭 `left/right.source` 区分，但 `match_id` 不唯一）。

**建议（最小必要修正候选）**: `match_id` 纳入 source 限定，例如 `cs:{left_source}:{left_eid}:{right_source}:{right_eid}`（对两端排序以保证无向性），或以两侧 `(source, event_id)` 排序后拼接/哈希。⚠️ 建议，需授权（见 §6）。

---

### 2.3 多次采集记录折叠 —— 【已证实】跨 run 折叠 + 非最新代表

**证据（`build_cross_source_matches.py:_fold_by_event` + `audit_log` 生成语义）**:

```python
def _fold_by_event(observations):
    best = {}
    for o in observations:
        eid = (o["event"] or {}).get("event_id"); src = o["source"]
        key = (src, eid)                      # ← 仅 source+event_id，不含 run_id
        if cur is None or o["obs_id"] < cur["obs_id"]:
            best[key] = o                     # ← 保留最小 obs_id
```

关键语义（已从 `audit_log.py:205` 与 `:141` 确证）:
- `run_id = uuid.uuid4().hex`（随机 UUID，**非时间序**）`audit_log.py:205`。
- `obs_id = f"{run_id}:{seq}"`（run 内 0-based 序号）`audit_log.py:141`。
- 真实 NDJSON 实测：`obs_id: "d1aefda7f15d4d4bb3a4088bbf496f58:0"`。

由此：
1. **跨 run 折叠**：`key=(source, event_id)` 不含 run_id → 同源同 event_id 跨多个 run（重复采集）**会折叠为一个代表**。
2. **min obs_id 无时间语义**：跨 run 比较 `"<random_uuid>:<seq>"` 是**对随机 UUID 十六进制做字典序**，与采集先后完全无关，既非最新也非最旧。
3. **会丢弃更新字段**：若同 `(source, event_id)` 在后一次 run 被采集到**修正过的字段**（如 source_url、program、performer、票价修正），只要该 run 的随机 uuid 恰好排序靠后，即被丢弃。

**探针实测**（同源 SHOAC event_id `evt-9` 出现在两个 run：run-A 旧 URL，run-B 新 URL；run-A uuid `a000…` 排序低，run-B `ffff…` 排序高）:
```
event_count = 2（3 个 run 折叠为 SHOAC+SPO 各 1）     ← 确认跨 run 折叠
SHOAC side chosen -> run_id: a000...(run-A) | source_url: OLD-URL   ← 选了旧记录
which run? A(old)=True | B(new)=False
```
→ **代表选择的是旧 run，sidecar 引用的 `source_url` 是 `OLD-URL`，最新的 `NEW-URL` 被丢弃**，且侧卡 provenance 指向旧 run_id/obs_id。

**结论**: 折叠策略确实折叠跨 run、确实可能丢失最新记录与更新字段、确实影响 provenance 正确性（指向非权威代表）。这是真实的数据新鲜度/追溯风险。

**按任务要求「不要默认修改折叠策略，先明确现有语义和实际风险」**: 语义已实证如上。**当前实际影响有限**（现部署每个源通常只产一个 run，容器内不会因重复采集冲突；多源各自 event_id 不同），因此在**未遭遇重复采集**前不构成现实错误。但一旦同一 event_id 在同源多次采集，min-obs_id（随机序）会静默选择非最新代表 → 需在接入前决定策略。

**建议（最小必要修正候选，可组合）**:
- 方案 A（推荐，最小）：折叠时在同 obs_id（即同 run）内保留最小 seq 保证确定性的同时，**跨 run 时优先 `event_json.last_updated` / `observed_at` 最大者**（该字段在真实 Event 中存在，见 SHOAC 行 `last_updated`／`observed_at`），避免随机序丢弃最新。
- 方案 B：折叠前先按 run 的 `observed_at`/run 元数据把「最新 run」作为权威源，再取该 run 内最小 seq。
- 若坚持保留当前「最小 obs_id」确定性语义（如为了与既有 `candidate_index` 一致而刻意选**最旧**），需在文档/报告明确「代表=最旧观测」并接受丢弃更新字段 —— 但现状是「随机序」而非「最旧」，并无稳定语义，故不推荐保留。
⚠️ 建议，需授权（见 §6）。

---

## 3. 其他边界审查结果

| 边界 | 结果 | 说明/证据 |
|---|---|---|
| 多来源两两配对 | ✅ 正确 | `compute()` 双层循环遍历折叠后代表，跳过同源；3 源同场探针得 3 对全 SAME_EVENT |
| 同源过滤 | ✅ 正确 | `if a["source"] == b["source"]: continue`；真源单源（SHOAC 75 事件）演练 `match_count=0` |
| 场馆/厅名规范化 | ✅ 正确 | `canonical_venue_and_hall` 走 `_split_trailing_hall` 把 SPO `东方艺术中心·音乐厅` 拆为 canonical `上海东方艺术中心`+hall `音乐厅`；探针实测两侧均归一，SHOAC↔SPO 匹配 SAME_EVENT；`_HALL_ALIASES`（音乐厅=东方音乐厅）、NCPA `·` 悬挂守卫均正确 |
| 缺失辅助字段 | ✅ 中性 | `_aux_conflict` 仅当双源都 `_present` 才比较；单侧缺失不构成冲突（`test_missing_auxiliary_is_neutral_not_a_conflict`） |
| 辅助字段冲突 | ✅ 正确 | 双源 performers/program/conductor 存在且 sim<0.4 → 把 ≥0.8 名称降为 POSSIBLE_MATCH（`test_auxiliary_conflict_downgrades_strong_name_to_possible`） |
| POSSIBLE↔SAME 升级条件 | ✅ 正确 | sim≥0.8（无冲突）→SAME；sim∈[0.6,0.8)+同团体 token→SAME；否则 POSSIBLE/<0.6 NOT；阈值 PROVISIONAL 有测试断言 |
| 空输入 / 损坏 NDJSON | ✅ 正确 | 空 `--input`→`NO_INPUT`（有测试）；`audit_log.replay` 计数损坏行并跳过，侧卡 runs 保留 `corrupted_lines`/`status` |
| sidecar 输出确定性 | ✅ 部分 | 匹配列表按 `(match_id, left.source, right.source)` 排序、折叠/输入路径均排序去重 → **匹配内容确定**；但顶层 `created_at` 为运行时刻（元数据，非匹配内容）→ 整体 JSON 非字节级确定，属合理 |
| provenance 完整性 | ✅ 正确（除折叠代表选择，见 2.3） | 双侧 `run_id/obs_id/event_id/source/source_url` 全保留；缺字段为 `null` 不伪造；`match_id` 前缀 `cs:` |
| 事件不修改 | ✅ 正确 | `match` 纯函数，`test_match_never_mutates_input_events` |
| 空 event_id / 缺 source | ✅ 正确 | `_fold_by_event` 丢弃无 event_id 或无 source 的观测（无法追溯） |

---

## 4. SHA-256 对照

重新计算三个文件 SHA-256，与实施报告逐一比对：

| 文件 | 本次重算 | 报告值 | 一致 |
|---|---|---|---|
| `pipeline/cross_source_matching.py` | `253701ac7d3bb057d80ddf18e4e9b479da2c7b877e9e07c6f2d976bbe6ec8a66` | 同 | ✅ |
| `scripts/build_cross_source_matches.py` | `a246e96d6d693d9a05b150bd1a32426ba3914bbef625619b827df0c1be051f40` | 同 | ✅ |
| `tests/test_cross_source_matching.py` | `14b43b5701939409e91ac93cb976dc6dc3a9670fe4d0813df330ad12ed6369f0` | 同 | ✅ |

三份 SHA-256 与实施报告完全一致：文件为报告所声明的同一版本，报告无篡改或版本漂移。

---

## 5. 是否存在真实缺陷

**存在 2 个「已证实的真实风险」+ 1 个「已证实的潜在缺陷」**，以及若干「待核实」项：

### 真实风险（影响正确性/追溯，建议处理）
1. **缺失 start_time 可判 SAME_EVENT**（§2.1）— 同日/同场馆/同厅不同场次存在误配风险。**已证实现行行为**。
2. **跨 run 折叠选非最新代表**（§2.3）— 重复采集时丢最新字段并指向旧 provenance。**已证实现行行为**。

### 潜在缺陷
3. **match_id 未按 source 限定**（§2.2b）— 跨源 event_id 字符串复用时可碰撞。当前多源未接入、单源部署不触发，属**潜在**（不构成现错误）。

### 待核实（无直接证据，不推测为缺陷）
- 真实数据中不同来源 `event_id` 字符串**是否实际复用**（需多源真实 run 才能确认，当前无）。
- 真实数据中同一 `(source, event_id)` **是否实际跨 run 重复采集**（当前各源每源一 run，无重复）。
- `event_name` 相似度 0.6/0.8 阈值在更广真实样本上的误报/漏报率（PROVISIONAL，需真实双源样本校准，任务已知）。
- `KNOWN_EMBEDDED_GROUPS` 未覆盖团体的边界召回（保守降为 POSSIBLE，非缺陷）。

---

## 6. 最小必要修正建议

按「最小、可追溯、保守」原则，建议仅在**接入真实双源验证前**评估以下（每个均为独立小改动 + 对应测试）：

1. **（建议优先）缺失时间上限**：`match()` 中当任一侧 `start_time` 缺失（另一侧明确）时，将最高判定从 SAME_EVENT 压到 **POSSIBLE_MATCH**（仅双侧明确一致才 SAME）。直接回应任务 §一.1。
2. **（建议）跨 run 折叠选最新**：`_fold_by_event` 跨 run 时以 `event_json.last_updated`（倒序）为权威代表，同 run 内保持最小 seq 确定性；或显式按 run 最新采集为准。回应任务 §一.3。
3. **（建议）match_id 限定 source**：`match_id` 改为双侧 `(source, event_id)` 排序拼接，消除潜在碰撞。回应任务 §一.2。
4. **（如采纳 1–3）新增对应合成测试**，不改任何 Frozen Core。

> 若采纳上述，需在实施报告中同步更新 `matching_rule_version`（如 `1.1.0-provisional`）并重算三文件 SHA-256（避免与既有报告/产物混淆）。

---

## 7. 修改授权需求

本轮为**只读审查**，未做任何修改。上述 §6 修正**均未实施**，需要用户/下一轮明确授权后方可进行：

- **已授权范围（本任务）**: 审查 + 交付本报告。❌ 未授权任何代码改动。
- **推荐授权项（待下一步）**: §6 的 1（缺失时间上限）、2（折叠选最新）、3（match_id 限定 source）三项连同各自合成测试。
- **仍不授权（延续既有边界）**: 接入正式推荐流程、真实 SHOAC↔SPO 匹配、自动合并、修改 Frozen Core / Event Schema / dedup / identity / publish / `current_run.json` / 历史 delivery。

建议下一步：ChatGPT 复核本报告后，就 §6 三项给出采纳/否决决定；若采纳，再做一轮「修正+最小测试」并重新审查。

---

## 附：审查方法

- 只读复读 `cross_source_matching.py`、`build_cross_source_matches.py`、`test_cross_source_matching.py` 全文，并结合冻结 `pipeline/dedup.py:66,119`、`pipeline/normalize.py:82-155`、`pipeline/audit_log.py:205,141,230 replay` 的复用接口确认语义。
- 以**内存/`/tmp` 合成数据**驱动探针实证三个重点问题与场馆归一（全部已清理，未写入项目文件）；复跑专项测试 `19 passed` 与完整套件从审查角度确认无回归（1465 passed / 4 既有失败，详见实施报告 §10）。
- 重新计算三文件 SHA-256 与报告比对。
- 未读取/修改任何 Frozen Core、SQLite、delivery、`current_run.json`。
