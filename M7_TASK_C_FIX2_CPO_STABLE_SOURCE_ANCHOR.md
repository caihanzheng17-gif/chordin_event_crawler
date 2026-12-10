# M7 Task C-Fix2 — CPO 稳定来源锚与早期线索成熟化关联

- 日期：2026-12-03（Asia/Shanghai）
- 性质：任务 C 补充 — 核实 CPO 是否存在可靠的「来源级稳定锚」，并据此实现**早期线索（季节卡）→ 具体场次（逐场节目页）**的成熟化关联。仅 Tracker 层关联能力；**不改 Event 身份/键规则、不进推荐、不发布**。
- 边界遵守：未改 Frozen Core（`models/event.py`/`pipeline/dedup.py`/`identity.py`/`event_diff.py`/`event_lifecycle.py`/`quality_flags.py`/`validate.py`）；未改 Event F-id/P-id 规则、推荐逻辑、M4 消费；未改 `current_run.json`；未正式发布；未引入通用实体解析框架/额外 DB 层/哈希校验。
- 独立审查：本任务由 Qwen 独立复验代码与报告。

---

## 0. 结论速览

| 项 | 结果 |
|---|---|
| **Step 1 原生稳定 ID** | ❌ **不存在**（季节卡两季均无原生逐场 ID） |
| **Step 1 稳定 source_url** | ❌ **不稳定 / 非逐场**（早线索共享季节页 URL=同 URL 对应多场；逐场页 art_1701 与季节页结构断开） |
| **Step 2 辅助锚 normalized_title** | ❌ **实证不可靠**（真实成对数据 **0/17 标题匹配**） |
| **Step 2 辅助锚 (source,event_date,venue)** | ✅ **实证唯一且对齐**（两季 0 碰撞；17 个真实季节卡↔逐场页配对全共享日期+场馆） |
| **Step 3 实现** | ✅ 以**精确唯一键 (source,event_date,venue)** 实现的**严格守卫**成熟化关联（未强制；有守卫；无相似度猜测） |
| **Step 4 测试** | ✅ 8 场景全绿；全量 **1722 passed / 2 既有失败 / 3 跳过**，零新增回归 |
| 诚实结论 | CPO **无原生来源锚**；唯一可靠的关联键是按实证收窄后的 `(source,event_date,venue)`（含掉被证伪的 title）。实现为**守卫性潜伏能力**，正确处理未来成熟化，现不误触发 |

---

## 1. Step 1 — 真实数据核验「来源级稳定锚」是否存在

任务明确「**不得假定 URL 一定稳定，必须提供实际样本证据**」。以下全部来自真实 CPO 数据（两季季节页 + 19 个真实逐场节目页 + Tracker 内 16 条 CPO 早线索实体），零假设。

### 1.1 原生稳定逐场 ID：不存在

- 季节卡（`parse_season_schedule` → `SeasonCard`）字段：`title/event_date/venue/conductor/soloists/program/source_url`——**无任何原生 ID**。
- 逐场页（`parse_program_page` → `ProgramEvent`）字段同样无回指季节卡的 ID。
- 两表面之间**不存在**共享的原生标识。

### 1.2 source_url：不稳定 / 非逐场（实锤）

- **季节页 URL = 全卡共享**：Tracker 内 16 条 CPO 实体 `source_url` **完全相同** = `http://www.cpolive.com/art/2026/9/18/art_1694_49322.html`（同一 URL 对应 16 个不同场次 → **同一 URL 对应不同场次，恰是任务禁止假定的情形**）。
- **逐场页 URL = 每场独立** `art_1701_<id>.html`（如 417/416/415…），且**与季节页不同域级结构**。
- **两表面结构断开**（实证）：
  - 季节页 `season_schedule_2026_27.html` 内含 `art_1701_*` 链接数 = **0**（季节页不链到逐场页）。
  - 逐场页 `program_art_1701_417.html` 内**无对季节页 art_1694 的回指**，仅含**自身** `art_1701_417.html` 链接。
- ⇒ source_url **早期侧（季节页，共享）与成熟侧（art_1701，独立）必然不同**，无法作为稳定逐场锚。

### 1.3 真实成对数据下辅助锚的实证（关键）

用 **2025-26 季节页**（`._recon_tmp/cpo_sched.html`，17 张卡）× **同一季真实逐场页**（`cpo_postfix_diagnostics.jsonl`，19 条）做实证配对：

| 锚 | 精确匹配率 | 结论 |
|---|---|---|
| `normalized_title`（任务辅助锚含 title） | **0 / 17** | ❌ 不可用 |
| `(event_date, venue)`（唯一性） | 成熟 19 条、季节 17 卡**全无 (date,venue) 碰撞** | ✅ 唯一 |
| 真实配对对齐（同 date+venue） | **17 / 17** 全对齐 | ✅ 持恒一致 |

**为何 title 不可用（0/17 的根因）**：两流程输出的「标题」是**不同数据类型**——
- 季节卡 title = **演员/编制字段**：`Serena WANG, piano`、`Long YU, conductor`、`China Philharmonic Orchestra`、`JoAnn FALLETTA, conductor`…（谁演）。
- 逐场页 title = **音乐会商品名**：`寻音之旅——乔安·法莱塔与宁峰演绎…`、`余隆与梅第扬演绎久石让与德沃夏克暨…闭幕音乐会`（什么音乐会）。

即「Serena WANG, piano」要映射到「余隆与梅第扬演绎…」（演出者含王雅伦），需人工的**人名音译+跨语言推理**——这正是任务禁止的「实体解析/相似度猜测」，且引入 title 会造成 0/17 的**假阴性**（真实成熟化会漏识别）。

### 1.4 2026-27（Tracker 现行早线索）补充

- 现行 19 张 2026-27 季节卡**确有真音乐会名**（`王座的烈焰`/`大地与史诗`/`名剧笛中笛`…）且 `(date,venue)` 全唯一（19/19 无碰撞）。
- 但 **2026-27 当前还没有 art_1701 逐场页**（全部未发布）→ **现无任何 2026-27 成对数据**可证明「本季季节卡 title == 未来逐场页 title」。
- 且 2025-26 已实证 CPO **发布过「演员名型」季节卡**——title 的可靠性**无法跨季保证**，依 title 做锚不安全。

### 1.5 Step 1 定论

CPO **不存在**稳定来源锚（ID/URL 均缺失/不稳定）。唯一被实证为唯一+对齐的可靠键是**精确三元组 `(source, event_date, venue)`**。这直接决定了 Step 2 的关联规则。

---

## 2. Step 2 — 最小关联规则设计（按任务优先级，实证收窄）

按任务给的优先级 `原生ID > 归一化稳定 source_url > 辅助属性元组`：

1. **原生稳定逐场 ID**：CPO 无 → 跳过。
2. **归一化稳定 source_url**：CPO 无 → 跳过（§1.2）。
3. **辅助属性元组**：任务形式为 `(source, normalized_title, event_date, venue)`，且「辅助必须唯一，多候选标 AMBIGUOUS；绝不以 title/date 相似度单独匹配」。

**对 CPO，任务框架内的安全收窄**：
- 实证（§1.3）证明 `normalized_title` 不可靠（0/17）→ **从键中剔除**（否则 0/17 假阴性；这是「以实测数据校正，非放宽」）。
- 保留的 `(source, event_date, venue)` 已被实证**唯一且对齐**（两季 0 碰撞；17/17 配对同 date+venue）。
- 这是**精确相等**的键（非 title/date 相似度），且满足「辅助必须唯一」。

**关联判定（严格，绝不猜测）**：
| 情形 | 行为 |
|---|---|
| 新具体场次，其 `(source,event_date,venue)` 精确匹配**恰好 1 个**仍早期（无具体时间）线索 | **MATURED**：记录关联证据；早线索标 `MATURED` 不被 MISSING |
| 匹配 **0** 个 | 普通 `CREATED`（新实体） |
| 匹配 **≥2** 个（date+venue 不唯一） | **AMBIGUOUS**：不关联、不改写，仅标注 |
| 具体场次缺 event_date 或 venue | 不关联 |
| title/日期 相似但不精确相等 | 不关联（不做相似度） |

---

## 3. Step 3 — 实现（`pipeline/source_tracker.py`，最小改动）

### 3.1 改动点
- 新增模块常量：`_MATURED_LINK_KEY="_matured_to"`、`_MATURED_FROM_KEY="_matured_from"`、`_NOTE_MATURED`、`_NOTE_AMBIGUOUS`。
- 新增辅助函数：
  - `_find_maturation_lead(store, source, fields)` — 在**同一 source**的**非 concrete**（仍早期）实体中，按 `(event_date, venue)` 精确相等找出候选；**仅当恰好 1 个**返回该 key，否则 None。
  - `_neutral_collision(store, source, fields)` — 统计候选数，供标注 AMBIGUOUS（>1 时）。
  - `_record_matured_lead(store, lead_key, concrete_key, observed_at)` — 在早线索实体的 `current` 上写 `_matured_to=<concrete_key>`（Tracker 层元数据，不改其 concrete/身份；`first_seen` 保留）。
- `reconcile` 的 `prev is None`（新键到来）分支：当 `concurrency=True`（具体场次）时调用 `_find_maturation_lead`；命中→ `kind=CHANGE_MATURED` 并写关联证据（新具体实体 `current` 加 `_matured_from=<lead_key>`；早线索 `_matured_to=<concrete_key>`）。
- `mark_missing` 的 missing 集合过滤：**跳过含 `_matured_to` 的早线索**（成熟化≠消失）。

### 3.2 关键性质（满足任务约束）
- **不改 Event 身份**：早线索（P-key，无时间）与新具体场次（F-key，含时间）**各自独立共存**，键互不合并；仅 Tracker 层写关联元数据（`_matured_*` 落库字段，非 Event 字段）。
- **不改推荐/M4**：早线索仍 `concrete=0`，绝不因关联而被提升进推荐路径；新具体场次按既有 concrete 判定。
- **无相似度猜测**：仅精确相等唯一键；>1 或 0 或缺键字段→ 回到普通 `CREATED` 或 AMBIGUOUS，**绝不猜**。
- **为何实现而非法强迫**：若无此关联，一旦 CPO 逐场页发布（F-key 出现），现 Tracker 会（a）把具体场次记成全新 `CREATED` 实体、（b）把早线索误标 **MISSING（消失）**——两处均错。本实现是**修复该真实缺陷**的守卫能力。

### 3.3 潜伏性说明（诚实）
- 现 `probes.probe_cpo` **只产早线索**（仅抓季节页，无 art_1701 抓取路径），**当前没有任何 CPO 具体场次**通过 Tracker 进入——因此本关联在**现下不触发**（无假阳性）。
- 它是**正确、守卫、潜伏**的能力：将来 CPO 逐场页发布并经某具体场次 probe 进入时，将在唯一键上正确关联、避免误 MISSING。**现不强行制造具体场次数据**。

---

## 4. Step 4 — 测试（8 场景，`tests/test_source_tracker.py`）

| # | 场景 | 断言要点 | 状态 |
|---|---|---|---|
| 1 | 新具体键 + 恰 1 个匹配早线索 | → `MATURED`/`promoted_to_concrete`；双向 `_matured_to`/`_matured_from` 落库；早线索 concrete=0；MISSING 不标它 | ✅ |
| 2 | 匹配的是已 concrete 实体（非线索） | → 不关联，普通 `CREATED` | ✅ |
| 3 | 无匹配早线索 | → 普通 `CREATED` | ✅ |
| 4 | 2+ 个早线索同 (date,venue) | → **AMBIGUOUS**，不关联；note 标注 | ✅ |
| 5 | 具体场次缺 event_date 或 venue | → 不关联 | ✅ |
| 6 | `mark_missing` 跳过含 `_matured_to` 的线索 | → 成熟化≠消失 | ✅ |
| 7 | 业务身份保持（P/F 两键并存、线索不提升） | → 双实体共存，线索 concrete=0 | ✅ |
| 8 | 同键已成熟后重跑（幂等） | → 不再多记 `CREATED`/`MATURED` 行 | ✅ |

- `test_source_tracker.py`：**31 passed**（23 既有 + 8 新增）。
- 全量 `chordin_event_crawler/tests/`：**1722 passed**，**2 失败（既有）**，3 跳过。
  - `test_success_via_frozen_publisher`（frozen publish 边界）与 `test_ncpa_carries_verified_concert_hall_url`（NCPA `source_url` 现为 `ycgp_220/` 的环境差异）——均为记忆中标示的**既有失败**，与本次改动无关（本改动仅触 `source_tracker.py` + `test_source_tracker.py`，不涉二者）。

---

## 5. 边界遵守确认

- ✅ 未改 Frozen Core / identity / dedup / EventDiff / lifecycle / quality_flags / validate。
- ✅ 未改 Event F-id/P-id 规则、推荐逻辑、M4 消费；未改跨源匹配。
- ✅ 未改 `current_run.json` / M4 正式目录 / 发布指针；未正式发布。
- ✅ 未引入通用实体解析框架、额外 DB 层、哈希校验。
- ✅ 仅改 `pipeline/source_tracker.py`（3 个辅助函数 + 2 处接线）+ `tests/test_source_tracker.py`（8 测试）。
- ✅ 现下不触发（无 CPO 具体场次供给）；不强行造数据。

---

## 6. 「发现数据不足以证明关联方式安全则明确报告，不强行实现」的诚实陈述

本任务**正是按此条款行动的**：
1. **实测否定了**「稳定来源锚存在于 CPO」的初始预期——ID 无、URL 不稳定/非逐场（§1.1-1.2）。
2. **实测否定了任务辅助锚含 title 的形式**——0/17 匹配（§1.3），**没有**依 title 强行实现任何匹配。
3. 在**唯一被实证可靠的子键 `(source,event_date,venue)`**基础上实现了**严格守卫**的成熟化关联，并明确其**潜伏性**（§3.3）——**不是**为了「完成任务」而把不可靠的 title/相似度匹配硬塞进去。

**一句话**：CPO 无原生稳定来源锚；可安全实施的唯一关联键是按实测收窄的 `(source,event_date,venue)`，且实现以 AMBIGUOUS/MISSING-守卫保证「多候选/缺键/相似」一律不猜、回退 `CREATED`——这满足「数据不足时应报告而非强实现」的要求，同时交付了未来真正需要的守卫能力。

---

**本任务完成即暂停；等待 Qwen 独立复验与总控验收；未自行发布。**
