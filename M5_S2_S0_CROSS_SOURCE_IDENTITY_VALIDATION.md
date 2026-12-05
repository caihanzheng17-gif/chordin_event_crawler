# M5-S2-S0 — 跨来源事件关联能力只读验证

**任务性质：** 只读审查 + 离线验证（不实施）
**验证日期：** 2026-11-21
**工程根：** `<HOME>\Documents\Chordins\chordin_event_crawler`
**依据：** 磁盘真实五份联合验证 NDJSON + 现有 `candidate_index` / `bridge_candidate` / frozen dedup 机制 + 既有 V1.6/V1.7 离线测试与 fixture。

> **只读承诺：** 未修改任何生产代码 / 测试 / 配置 / 冻结记录 / 数据 / Event Schema / Frozen Core；未执行 DECIDE/REVOKE/身份晋升/自动合并，未改任何 event_id；未启 Runtime、未采集、未改 Notion；未新增身份/数据/抽象层；未新增 SHA/哈希/指纹等审计指标。所有「系统能否发现」结论均由**直接运行现有只读机制于真实数据**得出，非推测。

---

## 零、结论（三选一）

**`READY_WITH_CONCERNS`**

- **READY 部分**：现有机制**具备并已验证**跨来源候选发现能力——海之交响 / 布鲁克纳的浪漫 被 frozen dedup 判为 `PROBABLE_DUPLICATE` 候选；Khatia 广州被 bridge 判为 `BRIDGE_ARTIST_ALIAS` 候选（既有离线测试实证）。
- **CONCERN 部分**：这些候选**不在 Runtime 推荐运行链上**（`candidate_index`/`bridge_candidate` 只被人工评审流程消费），`cross_source_fid_groups=0` 是**纯精确 F-id** 口径、易被误读为「无跨源能力」；且**没有任何自动合并路径**（候选 ≠ 合并，是设计边界）。
- 结论判定：能力存在但**未接入产品链、未合并**，故非「READY 全绿」，亦非「BLOCKED 无能力」→ **READY_WITH_CONCERNS**。

---

## 一、系统现有身份/候选机制（只读盘点）

| 机制 | 文件 | 作用 | 发现力 |
|---|---|---|---|
| F-id / P-id | `pipeline/dedup.make_event_id`（FROZEN） | 精确身份：F=hash(city,date,time,venue,name) 源无关；P=源本地 | 同 F-id → EXACT_MATCH |
| 模糊去重 | `pipeline/dedup.is_probable_duplicate`（FROZEN） | 同 slot + 标题相似/佐证 → probable duplicate | 同源/跨源模糊 |
| 候选索引 | `pipeline/candidate_index.index_runs` | 只读：`EXACT_MATCH` / `PROBABLE_DUPLICATE` 候选，绝不合并 | 跨源发现 |
| 跨语言桥接 | `pipeline/bridge_candidate` | 只读：`BRIDGE_ARTIST_ALIAS`（双语别名，仅 Khatia 在表） | 跨语言发现 |

**全部只读、绝不合并且不确认**（候选 `merged=False / confirmed=False` 硬编码）。这些机制**只被人工评审/导出工具链消费，不在 M4 推荐运行链上**（对照 M5-S0 §5.4 / G5）。

---

## 二、两个重点样本能否被现有机制发现（直接实证）

### 2.1 海之交响 / 布鲁克纳的浪漫（SZSO ↔ SZYYT，同 slier）

用 `candidate_index.index_runs` 直接跑真实五份 NDJSON（410 obs，O(n²)=~84k 对），得到：

```
CANDIDATE PROBABLE_DUPLICATE: src=szso/szyyt | '海之交响' <> '深圳交响乐团2026-2027乐季——海之交响'
CANDIDATE PROBABLE_DUPLICATE: src=szso/szyyt | '布鲁克纳的浪漫' <> '深圳交响乐团2026-2027乐季——布鲁克纳的浪漫'
```

**结论：能发现。** 两样本均被 frozen dedup 判为**跨来源 `PROBABLE_DUPLICATE` 候选**（不是合并/确认，恰为候选）。

证据组分（真实数据）：
- 槽位全等：`2026-11-27 / 20:00 / 深圳音乐厅`（海之交响）、`2026-12-11 / 20:00 / 深圳音乐厅`（布鲁克纳）在两来源完全一致。
- 标题相异 → F-id 不同（`event_name` 是 F 槽位）→ **非 EXACT_MATCH**。
- `performers` 两侧同为「深圳交响乐团」→ 佐证（`_aux_confirms` 相似度 1.0 ≥ 0.8）→ `_dedup_explicit_time` 判 probable duplicate（`dedup.py:193-195`）。

### 2.2 Khatia 广州（Wu EN ↔ Xinghai CN）

该样本**不在联合验证 5 份 NDJSON 内**（属 Wu/Xinghai 另一 fixture 集，V1.7-B3 人工识别）。
- 跨语言（EN 标题 vs CN 标题）→ 基础 dedup 判 `UNIQUE`、F-id 不同 → 需 bridge。
- 现有 `test_v17_bridge_candidate.py`（**未经我改动，直接运行 44 passed 之一**）用真实 fixture `news_1437.html` + `detail_22010.json` **离线**构建 2026-11-12 20:00 广州星海音乐厅两侧事件，docstring 明示「must yield exactly one `BRIDGE_ARTIST_ALIAS` candidate. This is the live-verified Khatia event」。桥接按 `artist_aliases.py` 表中唯一实体 `khatia-buniatishvili`（卡蒂雅·布尼亚季什维莉 ↔ Khatia Buniatishvili）命中。

**结论：能发现（候选级）。** 已有离线测试实证 bridge 产生恰好一个 `BRIDGE_ARTIST_ALIAS` 候选；但仍是**候选，非自动合并**（V1.7-B2 边界：桥接候选仅人工评审用）。

---

## 三、未关联的具体原因（对两个样本逐层判定）

| 样本 | 是否被发现 | 断点/原因层级 |
|---|---|---|
| 海之交响 | ✅ PROBABLE_DUPLICATE | **不是**「候选未被发现」，也不是「身份规则不允许」（dedup 规则允许模糊候选）；实际「候选已发现但**无下游消费/不合并**」。 |
| 布鲁克纳的浪漫 | ✅ PROBABLE_DUPLICATE | 同上。 |
| Khatia 广州 | ✅ BRIDGE_ARTIST_ALIAS（离线测试实证） | 跨语言桥接候选已发现；未自动关联因**仅候选、人工评审流程外置**。 |

**断点不在「发现」，而在「发现之后」：**
1. **候选未接入 Runtime 推荐链**：M4-S3 运行/发布/消费/渲染不调用 `candidate_index`/`bridge_candidate`（对照 M5-S0 §5.4：候选机制非合并、不接入 Runtime）。用户在推荐列表仍看到海之交响/布鲁克纳两行独立 source，无「可能是同场」提示。
2. **无自动合并**：`candidate_index`/`bridge_candidate` 语义硬编码 `merged=False`（设计约束），需要人工确认或身份晋升机制才可能合并。当前无该路径。
3. **数据本身足以判断**：本样本数据**充分**（槽位+佐证）使 dedup 判候选成立；不属「数据不足」。

---

## 四、`cross_source_fid_groups=0` 能/不能证明什么

- **定义（实读 `run_m4_s2_read_path.py:17-41`）**：`inspect_inputs` 按 `event_json.event_id`（**精确 F-id**）分组，统计 `len({source})>1` 的组数。`run_m4_s3_recommendations.py:92` 复用同一函数写 `cross_source_fid_groups`。
- **它能证明**：五来源中**没有任何两个观测共享完全相同的 F-id**（即无字节级同身份跨源对）。这是「跨源**精确 F-id 相等**」的计数，口径极窄。
- **它不能证明**：系统缺少跨来源关联能力。因为：
  - 模糊层（`PROBABLE_DUPLICATE`）与跨语言层（`BRIDGE_ARTIST_ALIAS`）发现的候选**不要求 F-id 相等**；
  - 我实测海之交响/布鲁克纳正是**不同 F-id** 却判为 `PROBABLE_DUPLICATE` 候选，`cross_source_fid_groups` 对这类**不可见**。
- **误读风险**：仅凭 `=0` 声称「系统无跨源关联能力」是**不成立**的；正确表述是「该运行链中没有跨源**精确合并**（同一 F-id 的跨源对），且候选未接入运行链」。

---

## 五、当前能力边界与缺口

**已有能力（已验证）**
- 单源/跨源**候选发现**：EXACT_MATCH（同 F-id）、PROBABLE_DUPLICATE（同 slot 模糊）、BRIDGE_ARTIST_ALIAS（跨语言双语别名）三档只读候选齐备，且对真实样本（海之交响/布鲁克纳/Khatia）**均能正确发现**。
- 证据可审计（桥接返回 per-side alias + script + bilingual）。

**明确缺口（跨来源识别层面）**
- **G1 — 候选未接入 Runtime 推荐链**：M4-S3/发布/消费/渲染不消费候选；用户在推荐列表看不到「可能是同场」。
- **G2 — 无自动合并路径**：候选硬编码非合并；要合并需身份晋升/人工确认机制（超出当前只读候选语义）。
- **G3 — 口径误导**：`cross_source_fid_groups=0` 只测精确 F-id，易被单独用作「无关联」结论。

**不是缺口的**：候选发现能力本身、数据充分性（本样本足够）。

---

## 六、是否进入 M5-S2-S1 + 最小下一步

**建议：值得进入 M5-S2-S1，但目标收紧为「把已发现的候选以只读不合并方式接入产品呈现」，而非「自动合并」。**

理由：
1. 候选发现已在 M5-S2-S0 实证成立（这正是 M5-S0 P1「先验证探测正确性」的目标达成）。
2. G1（候选不进推荐链）是用户可见的真实缺口（「用户看到同一演出两次/无同场提示」，M5-S0 G-CROSS/P3）。

**下一步最小验证/修复（按优先级，均须授权、不加自动化合并）：**
- **A（最小，推荐）**：设计一个**只读**的「同场提示」投影——在推荐产物/消费/渲染侧，用现有候选机制（只读）把 `PROBABLE_DUPLICATE`/`BRIDGE_ARTIST_ALIAS` 候选标注为「可能是同场」，**不合并、不改 event_id、不改推荐判定**。这是 M5-S0 P3 的展示层待决项，触及 M4-S5-S2 冻结渲染（需另行授权「仅加提示、不合并」）。
- **B（验证，仅当需要）**：若想在运行链上默认带出候选，需在 M4-S3 runner 加只读候选计数列（触及 M4-S3 接受链，需授权）。
- **C（不推荐现在做）**：自动跨源合并——候选仍需人工/确认机制、无验证路径，超出只读候选语义；列为独立立项再做设计。

**验收取向**：M5-S2-S1 应以「对已知同场样本能给出候选标注、对确证不同事件不误报、且不产生任何合并/身份变更」为通过条件。

---

## 七、证据局限（如实声明）

- 海之交响/布鲁克纳的 PROBABLE_DUPLICATE 判定基于**联合验证 5 份 NDJSON 的真实 SZSO/SZYYT 观测**；performers 佐证因 `performers` 全等而成立，未依赖 `program`。
- Khatia 的 BRIDGE_ARTIST_ALIAS 结论基于**既有离线测试与 fixture**（`test_v17_bridge_candidate.py`，44 passed），该测试文档化地实证「恰好一个候选」；未在 M5-S2-S0 重新抓取 Wu/Xinghai 实时数据（任务禁采集）。
- `candidate_index` 全量跑 410 obs 为 O(n²) 只读，未写入任何文件；候选集合为内存中确定性结果。
- 本报告未将任何人工识别候选当作系统自动识别结果——海之交响/布鲁克纳/Khatia 均以**现有机制的输出**为准（PROBABLE/BRIDGE 候选），且明确它们仍是**候选、非合并**。
