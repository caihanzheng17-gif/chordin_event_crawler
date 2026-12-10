# BJ-SH-S6-0 — 北京与上海推荐覆盖现状只读盘点

- 日期：2026-11-22
- 性质：纯只读。未修改任何源码/测试/SQLite/推荐输出，未运行真实网络采集，未新增来源/分页，未触碰 Frozen Core、Event Schema、dedup、identity、recommendation_filter；未以哈希/文件指纹验收。
- 方法：直接读取真实 SQLite/NDJSON、harness 源码、测试、推荐交付产物；区分**真实数据 / Fixture 数据 / 历史运行 / 当前推荐输出**，不把 fixture 数量当真实覆盖。

---

## 0. 术语与当前推荐链路基准

**当前推荐输出**（「现存/消费中」，唯一被消费/渲染的权威清单）：
- 交付归档：`m4_s5_s1_root_sIVxcE\M4_S3_RUNS\20261117-203108-778093`（`current_run.json` 指向它；`local_today=2026-11-17`）。
- CSV：`m4_s3_recommendations.csv`（32 推荐行）；渲染：`M4_S5_S2_rendered\20261117-203108-778093\recommendations.md`；叠层：`M5_S2_S3\out2\recommendations_with_hints.md`（10 条 INCLUDED）。
- **输入集（manifest 共 5 个 NDJSON，evidence=REAL_RUNTIME）**：`szyyt×2`、`szso`、`meet-in-shanghai`（乐游）、`szbo`。
- **产出城市**：32 行推荐、10 条 INCLUDED **全部 city=深圳**（来源 szyyt/szso/szbo）。meet-in-shanghai（上海）作为输入但不贡献任何推荐行。
- 快照日期：**2026-11-17**（`local_today`）。所有「当前输出」均以此快照为准。

---

## 1. 北京覆盖结论

### 1.1 真实数据（北京在链内唯一真实来源 = 北京音乐厅 BMH）
- 真实运行：`.beijing_music_hall_run_20261122/`（11-22 采集，REAL，非 fixture）：
  - observations **7** / events **7**；`crawl_runs`：source=北京音乐厅，`ok_with_output`，`audit_status=complete`。
  - **VERIFIED = 3**，**CLASSICAL = 3**，**VERIFIED+CLASSICAL+recommendable=True = 3**：
    | event | date | start | price | ticket |
    |---|---|---|---|---|
    | 打开音乐之门——无声之声·张楚晗音画钢琴独奏会 | 2026-11-22 | 19:30 | ¥99–399 | ON_SALE |
    | 打开音乐之门·弦音漫游·马魏家小提琴音乐会 | 2026-11-28 | 19:30 | ¥99–499 | ON_SALE |
    | 乐见古典·盛原演绎勃拉姆斯晚期钢琴作品独奏音乐会 | 2026-12-19 | 19:30 | ¥99–499 | ON_SALE |
  - 其余 4 条 NEEDS_CHECK（CNSO×2、拉德斯基、凯旋之夜）不可推荐。
- 北京在链内**仅此一个真实来源**；无其他北京来源（NCPA、CNSO、CPO、北京旅游网、Wu北京）有 REAL_RUNTIME 产物。

### 1.2 当前推荐输出中的北京
- **北京音乐厅 3 条可推荐事件未进入当前推荐输出。**
- 证据：全文搜索 `北京音乐厅` 在 `m4_s5_s1_root_sIVxcE/`、`M4_S5_S2_rendered/`、`M4_S3_validation_output/` 的 md/csv/json **0 命中**；当前交付 INCLUDED 10 条 city 全为深圳。

### 1.3 为何未进入（查明根因）
- **是「数据尚未汇入当前主库/推荐重建输入集」，而非「推荐流程拒绝该来源」。**
  - 当前推荐输出由 `current_run.json` → 交付 `20261117-203108-778093` 重建，其输入（manifest）固定为 5 个 NDJSON（szyyt×2/szso/meet-in-shanghai/szbo），**不包含** BMH 的 `.beijing_music_hall_run_20261122/_____-….ndjson`。
  - BMH 真实采集发生于 **11-22**，晚于当前交付快照 **11-17**——是时间与输入集问题，非过滤问题（BMH 事件 city=北京 不在 NEEDS_REVIEW 黑名单，`recommendation_filter` 会接受，见 BJ-SH-S5 §5.3 实证 INCLUDED）。
  - 因此：BMH 数据现存于**独立隔离目录**，从未被发布/接入当前推荐重建。

**北京覆盖结论**：真实数据层面北京**有 3 条可推荐**（北京音乐厅，含真实票价，唯一非深圳可推荐来源）；但**当前推荐输出北京=0**，原因是 BMH 真实运行尚未被汇入当前主推荐链（未发布/未加入重建输入）。**这是「已产出未消费」状态，不是「无数据」状态。**

---

## 2. 上海覆盖结论

### 2.1 上海来源盘点（adapter / fixtures / 定向测试 / harness / 真实运行 / 真实可推荐）

| 来源 | adapter | fixtures | 定向测试 | 可运行 harness | 真实运行产物 | 真实可推荐 |
|---|---|---|---|---|---|---|
| LeYou 乐游（meet-in-shanghai） | ✅ `sources/leyou_shanghai.py` | ✅ `fixtures/leyou_shanghai/`(16) | ✅ adapter/detail/lifecycle/r2/e2e | ✅ `run_leyou_shanghai.py` | ✅ `.m4_s3_s3_leyou_run_20261117/`（**330 obs**，已在当前链） | **0** |
| 上海音乐厅（shanghai_music_hall） | ✅ `sources/shanghai_music_hall.py` | ✅ `fixtures/music_hall/`(4) | ✅ adapter + `test_bj_sh_s1_…` | ✅ `run_shanghai_music_hall.py`（**offline 模式**） | ❌（无真实 run 目录，仅 offline/fixture） | 真实=无；fixture 3 条可推荐但日期 2026-08 已过窗（OUTSIDE_WINDOW） |
| 上海交响乐团（sso） | ✅ `sources/sso.py` | ✅ `fixtures/sso/`(9) | ✅ adapter + `test_bj_sh_s2_…` | ✅ `run_sso_offline.py`（**offline 模式**） | ❌（无真实 run 目录，仅 offline/fixture） | 真实=无；fixture 1 条可推荐（21756）但非真实 |
| SHOAC 东方艺术中心 | ✅ `sources/shoac.py` | ✅ `shoac_*.json`(4) | ✅ `test_shoac_adapter.py` | ❌（仅 `shoac_smoke.py`） | ❌ | 无（且 BJ-SH-S4 判 CLASSICAL 判定不可靠） |
| Anticket（共享票务端） | ✅ `sources/anticket.py` | ✅ `fixtures/anticket/`(5) | ✅ `test_anticket_adapter.py` | ❌（仅 `anticket_smoke.py`） | ❌ | 无 |

### 2.2 上海真实推荐覆盖
- 当前链内唯一上海真实来源 = **LeYou（meet-in-shanghai）**：真实 330 obs，**recommendable=0**（全 NEEDS_CHECK、无 program/performers，S4 已证）。
- 上海音乐厅、sso：harness 存在但**仅 offline/fixture 模式**，无真实运行；其fixture 可推荐事件日期皆已过推荐窗（honest，未虚构未来 fixture）。
- SHOAC、Anticket：有 adapter+fixtures+测试，但**无 run harness / 无真实运行**。

**上海覆盖结论**：真实推荐覆盖 **= 0**。全部上海来源要么已在链但真实产出 0 可推荐（LeYou），要么仅离线 fixture 能力（上海音乐厅/sso），要么连 harness 都没有（SHOAC/Anticket）。任何上海真实可推荐覆盖**均未实证**（所有「上海可推荐」仅为 fixture 级，不得计为真实覆盖）。

---

## 3. 当前推荐链路是否消费北京音乐厅数据

**否。** 当前推荐输出（交付 `20261117-203108-778093`，唯一被消费/渲染的清单）：
- 其重建输入为 5 个 NDJSON（szyyt×2/szso/meet-in-shanghai/szbo），**不含北京音乐厅**；
- 北京音乐厅真实运行（11-22，3 条可推荐）位于**独立隔离目录** `.beijing_music_hall_run_20261122/`，从未被发布/接入当前推荐重建；
- 因此当前推荐输出 0 条北京、0 条上海，全部为深圳。

**根因定性**：非过滤拒绝，而是**数据未汇入**——BMH 真实数据已产出但未消费（未发布进主链/未加入重建输入集）。

---

## 4. 北京/上海跨来源重复或同场（只报告证据明确项）

- 对当前真实数据联合集（`.m4_s3_s4_joint_validation_20261117/input/`：szyyt×2/szso/szbo/meet-in-shanghai）跑 `candidate_index.index_runs`（只读、不 merge、不改 dedup/identity）：
  - 跨来源候选：**仅 深圳来源之间** —— `szso↔szyyt` 8 条（PROBABLE_DUPLICATE）+ `szyyt↔szyyt` 28 条（EXACT_MATCH，源内）。
  - **meet-in-shanghai（上海）未参与任何跨来源候选**（involved sources = {szso, szyyt}，不含 meet-in-shanghai）→ 上海当前无跨来源重复/同场证据。
- **北京**：链内唯一真实来源 BMH 是单源（7 事件），无第二北京真实来源可比对 → 当前无北京跨来源重复证据。
- 所有 candidate 均为「候选/提议」，`candidate_index` 永不 merged/confirmed（`merged=False`、`confirmed=False`）；当前链中**无任何被确认/合并的跨来源同场重复**。
- （历史/参考：memory 记有北京端跨源样本 V1.7-B3 与 Khatia 跨源，但均未在当前 REAL_RUNTIME 数据集中，非本盘点对象。）

---

## 5. 候选来源接入成本 vs 真实推荐价值（优先级）

| 候选 | 真实可推荐（已实证） | 接入/剩余成本 | 价值 | 判断 |
|---|---|---|---|---|
| **北京音乐厅 BMH** | **3**（真实，含票价 ¥99–499） | 已接入（harness+E2E+真实 run 完成）；**仅剩「发布/接入主推荐链」一步**（无新代码，走既有 publish/rebuild 消费流程） | 高：非深圳、真实票价、场馆级干净 | **★ 最优先** |
| 上海音乐厅（shanghai_music_hall） | 真实未实证（fixture 3 条已过窗） | harness 已有(offline)；需补真实采集 | 中 | 次选候选 |
| sso（上海交响） | 真实未实证（fixture 1 条可推荐） | harness 已有(offline)；需补真实采集 | 中低 | 次选 |
| LeYou 乐游 | **0**（真实已入链） | 已在链；需深挖为何 0 可推荐（缺 program/performers） | 低（当前 0） | 低 |
| SHOAC | 真实未实证（且标题判 CLASSICAL 不可靠，S4 已证） | 无 harness，需新建 + 缺音乐元数据 | 低 | 低 |
| Anticket | 无 | 无 harness | 低 | 低 |

**最优先候选 = 北京音乐厅（BMH，北京）**：
- **它是当前唯一具备「真实可推荐覆盖」且非深圳的来源**（3 条 REAL，含真实票价，北京端）。
- 接入成本已是四/六源中最低且**已基本完成**：harness（BJ-SH-S5）已过 10 E2E + 全量 1421 绿；真实运行（11-22）已产出并通过 S5-3-C 独立审计。
- 与其余候选（上海各源真实覆盖均为 0/未实证）相比，BMH 是**唯一已被真实验证、只差一步消费即可进入推荐输出**的来源，边际成本最低、确定性最高。

---

## 6. 下一阶段建议（仅建议，不实施）

1. **最高优先：把既有的北京音乐厅真实运行汇入当前主推荐链**——将 `.beijing_music_hall_run_20261122/` 的 NDJSON 作为真实输入并入（重新发布/rebuild 当前交付），让 3 条北京可推荐（含真实票价）进入推荐输出。这是「数据已产出、补一次消费」，不是新来源接入。
2. 北京其余来源（NCPA/CNSO/CPO/北京旅游网/Wu北京）若要继续扩北京面，需分别做真实运行验证后才谈覆盖；不在本阶段。
3. 上海若想获得真实覆盖：在上海音乐厅 / sso 上做一次**真实采集实验**，验证其真实日期/元数据能否产生 in-window 可推荐（当前仅 fixture 级能力）；LeYou 需先查明真实 0 可推荐的根因（缺 program/performers），否则价值仍为 0。
4. 跨来源重复：当前唯一跨源候选为深圳内部（szso↔szyyt），北京/上海均无证据；后续接入 BMH 进主链时可顺带复核其与北京端其他来源是否产生跨源候选，但**不在本阶段实施**。

---

## 7. 最终盘点速览

| 维度 | 北京 | 上海 |
|---|---|---|
| 真实来源数（在链） | 1（北京音乐厅） | 1（LeYou 乐游） |
| 真实事件数 | 7（BMH） | 330（LeYou） |
| 真实 VERIFIED | 3 | 0 |
| 真实 CLASSICAL | 3 | 0 |
| 真实 VERIFIED+CLASSICAL+recommendable | **3** | **0** |
| 当前推荐输出（INCLUDED） | **0**（数据未汇入） | **0** |
| 跨来源重复证据（当前真实集） | 无 | 无 |
| 是否有待消费的真实可推荐 | **是（3 条）** | 否 |

**核心事实**：当前推荐输出（11-17 快照）100% 深圳。北京有 3 条真实可推荐（北京音乐厅）但**尚未汇入主链**——是「已产出未消费」；上海真实可推荐覆盖 = 0。最优先候选 = **北京音乐厅**（已接入、真实验证、仅差消费一步）。
