# R2 — HK Phil 候选交付轻量验收报告

- **日期**：2026-12-10
- **性质**：只读轻量验收——只核实 `R2_HONGKONG_HKPHIL_IMPLEMENTATION_REPORT.md` 对应候选交付的一致性、既有证据与测试口径；不重审 Adapter/分类器/M4 逻辑，不扩大为全项目审计
- **约束**：零写操作（未改代码/数据库/正式运行数据/候选数据）；未切换 `current_run.json`；未重新采集；未重新构建正式 M4；未 Git commit/push；未更新 Notion；未触碰 Frozen Core；未扩大到其他来源/城市

---

## 判定总览

**PASS**（含 1 项需澄清的「对比口径」说明，非阻断项）。

- 候选交付物一致性：**PASS**
- 原有五城零回归：**PASS**（结论成立；补充对比口径澄清）
- 香港窗内新增 5 条记录证据：**PASS**
- 测试统计口径：**已澄清**（两个数字对应不同命令，有交集）

---

## 1. 三项数据核对结论

### 1.1 候选交付物一致性 — PASS

核对对象：`.r2_hk_candidate_m4_20261210/`

**manifest 统计口径 vs 实际产物逐项一致**：

| 项 | manifest | 实际核对 | 一致 |
|---|---|---|---|
| `rebuild` | PASS | `build_manifest.json`（构建时原始捕获）同 PASS | ✅ 可追溯 |
| `run_id_conflicts` | `{}` | `inspect_inputs` 无冲突 | ✅ |
| `runs_rebuilt` | 17 | inputs/ 17 个 NDJSON | ✅ |
| `counts.observations` | 809 | 17 个 NDJSON event 行合计 **809** | ✅ |
| `counts.recommendable_rows` | 204 | CSV 行数 **204** | ✅ |
| `status_counts` | OUTSIDE_WINDOW 133 + INCLUDED 71 = 204 | CSV 同（133+71=204） | ✅ |
| `on_sale_subset_count` | 30 | CSV「INCLUDED & ticket_saleable=True」= **30** | ✅ |
| `local_today` | 2026-12-10 | 香港本地日 | ✅ |

**56 条 HK Phil 输入**：`inputs/hkphil-ca3857f9….ndjson` event 行 = **56**，与真实采集源 `.r2_hk_precheck/run_real/audit/hkphil-ca3857f9….ndjson` **SHA256 完全相同**（`4cd8ffaa34425401`），run_id 一致；56 条完整计入构建（observations 809 含之）。

**42 条 VERIFIED+CLASSICAL**：hkphil NDJSON 内 `data_status=VERIFIED AND music_scope=CLASSICAL` = **42**；CSV 中 `source=hkphil` 行 = **42**，且全部 `is_recommendable=1`。与报告 §5/§7 统计一致。

**rebuild PASS 可追溯**：`build_manifest.json` 为构建时命令的标准输出快照（PASS），`m4_s3_manifest.json` 同样 PASS，两者 count/status 值完全一致，形成双证据。

> 口径说明（非不一致）：`observations=809`（原始 event 行）与 `events_projected=743`（Event V1.1 投影）之差为投影层的多来源/最新身份折叠，属既有机制正常行为。

### 1.2 原有五城零回归 — PASS（含对比口径澄清）

**同 today（2026-12-10）严格对比**（16 源基线重跑 vs 17 源候选，同一 today 消除窗口差异）：
- 五城 recommendable 行数：base **162** = cand **162**
- **REMOVED = 0**（基线五城无一行在候选中缺失）
- **ADDED = 0**（候选五城内无任何新增行；其中 **hkphil 新增 = 0**、**非香港新增 = 0**）
- 五城 INCLUDED 逐条一致：北京 **20=20**、上海 **14=14**、天津 **5=5**、广州 **13=13**、深圳 **14=14**
- 全部 35 条深圳行身份（event_id+date+time）在 16 源基线与候选中完全一致

**与正式基线（today=2026-12-09）**：正式五城 **162 条** recommendable 记录在候选中**全部保留（present=162，lost=0）**，无一因加入 hkphil 丢失。

> **对比口径澄清（重要）**：正式基线按其生成日的 `today=2026-12-09` 构建，INCLUDED 组合如 深圳=8 / 北京=21 / 上海=15；而报告 §8 引用的五城统计（深圳14/北京20/上海14）是**同 today=2026-12-10 基准线**口径。二者差异完全来自 today 12-09→12-10 的**30 天窗口自然滑动 1 天**（例如深圳 6 条 `2027-01-09` 场次在 12-09 窗口到 01-08 属窗外、滑到 12-10 后进窗）——**16 源基线单独重跑同样会出现深圳 8→14 的窗口变化**，与 hkphil 无关。同 today 口径下五城零回归绝对成立。报告 §8 的统计本身可复现，但应注明所用 today 口径。

### 1.3 香港窗内新增 5 条记录证据 — PASS

5 条窗内 `INCLUDED` 均来自 `source=hkphil`、`city=香港`（`all city==香港=True`）、`music_scope=CLASSICAL`、`data_status=VERIFIED`，event_id 全部唯一：

| event_id | 名称 | 日期/时间 | 场馆 | 分类 | 推荐状态 |
|---|---|---|---|---|---|
| `1ea4871fa3ffc9e0` | 中国联通荣誉呈献：钦米尼亚尼卓夫的胡桃夹子 | 2026-12-18 19:30 | 香港文化中心/音乐厅 | CLASSICAL / VERIFIED | INCLUDED |
| `d770038802e848f6` | 中国联通荣誉呈献：钦米尼亚尼卓夫的胡桃夹子 | 2026-12-19 17:00 | 香港文化中心/音乐厅 | CLASSICAL / VERIFIED | INCLUDED |
| `2566b45291e06692` | 中国工商银行（亚洲）荣誉呈献：节庆华彩：张贝芝的梦幻圣诞乐章 | 2026-12-22 19:30 | 香港文化中心/音乐厅 | CLASSICAL / VERIFIED | INCLUDED |
| `cf68899446d450d9` | 中国工商银行（亚洲）荣誉呈献：节庆华彩：张贝芝的梦幻圣诞乐章 | 2026-12-23 19:30 | 香港文化中心/音乐厅 | CLASSICAL / VERIFIED | INCLUDED |
| `3ff1e13c82a593d5` | 太古轻松乐聚系列：杜博斯与魔幻的莱格管风琴 | 2027-01-06 19:30 | 香港文化中心/音乐厅 | CLASSICAL / VERIFIED | INCLUDED |

**42 与 5 的统计关系（闭环）**：hkphil 候选 recommendable = **42**（VERIFIED+CLASSICAL，全 `is_recommendable=1`）＝ **INCLUDED 5**（30 天窗内 12-10~01-09）＋ **OUTSIDE_WINDOW 37**（2027 年 1 月以后）。5 条新增全部为香港文化中心音乐厅场次，无误标、无重复。

---

## 2. 测试统计口径说明

**两个数字对应两组不同命令（有交集）**，各文件独立计数：

| 文件 | 测试数 |
|---|---|
| `tests/test_hkphil_adapter.py`（本轮新增） | 17 |
| `tests/test_m4_s3_recommendation_filter.py` | 27 |
| `tests/test_dedup_d1_boundary.py` | 11 |
| `tests/test_tjyy8_adapter.py` | 18 |
| `tests/test_recommend.py` | 14 |
| `tests/test_dedup.py` | 2 |

- **报告 §4「73+ 项」** = 命令 A（4 文件：`hkphil + filter + dedup_d1 + tjyy8`）→ `17+27+11+18 = 73 passed`
- **末次「58 passed」** = 命令 B（3 文件：`hkphil + filter + recommend`）→ `17+27+14 = 58 passed`
- **重叠**：命令 A、B 均含 `hkphil(17)` 与 `filter(27)`，交集 **44 项**；故 73 与 58 是两个不同但重叠的子集，**不是同一口径的两次计数**。
- **最终完整相关测试**：以上 6 个直接相关文件（均与新增 hkphil 及城市/时区配置改动相关）的全并集 `pytest tests/test_hkphil_adapter.py tests/test_m4_s3_recommendation_filter.py tests/test_dedup_d1_boundary.py tests/test_tjyy8_adapter.py tests/test_recommend.py tests/test_dedup.py` → **89 passed**（每个测试恰好跑一次，无重叠重复）。

未扩大执行全项目无关测试（不追求更大数字）；本结论文书应对后续以 **89 passed（6 个直接相关文件）** 为最终口径。

---

## 3. PASS / BLOCKED 判定

**判定：PASS。**

| 核对项 | 结论 |
|---|---|
| 候选交付物一致性 | ✅ PASS |
| 原有五城零回归 | ✅ PASS（含对比口径澄清） |
| 香港新增记录证据 | ✅ PASS |
| 测试统计口径 | ✅ 已澄清 |
| `current_run` 未切换 | ✅ 仍 `20261209-225954-000948` |
| 只读/零写约束 | ✅ 全程未改任何产物 |

---

## 4. 待处理项

无阻断性待处理项。可选的后续文稿修正（非数据问题）：

1. **报告 §8 五城统计口径标注**：`R2_HONGKONG_HKPHIL_IMPLEMENTATION_REPORT.md` §8 的五城 INCLUDED（北京20/上海14/深圳14/广州13/天津5）为**同 today=2026-12-10 基准线**口径，与正式基线（today=2026-12-09，如深圳8）的 INCLUDED 组合不同源（窗口自然滑动 1 天）。建议在报告中显式注明对比所取 `today`，避免读者按正式基线直接比对而误读为回归。
2. **测试数字统一**：报告内「73+」与「58」为两组重叠子集，建议统一引用最终口径 **89 passed（6 个直接相关文件）**，并注明各命令组成，消除口径歧义。

> 以上两项仅为**文档口径澄清**，不涉及任何数据、代码或候选产物改动。

---

## 5. 证据位置

- 候选交付：`.r2_hk_candidate_m4_20261210/{inputs, m4_s3_manifest.json, build_manifest.json, m4_s3_recommendations.csv}`
- 真实采集 NDJSON：`.r2_hk_precheck/run_real/audit/hkphil-ca3857f9…ndjson`（候选 inputs 内为其 SHA256 相同副本）
- 正式基线：`M4_S3_RUNS/20261209-225954-000948/m4_s3_recommendations.csv`、`m4_s3_manifest.json`
- 实施报告：`R2_HONGKONG_HKPHIL_IMPLEMENTATION_REPORT.md`

**最终结论**：候选交付与报告一致，五城零回归成立（同 today 口径），香港 5 条窗内新增记录证据完整，测试口径已澄清并通过（89 passed）。**验收 PASS**。正式发布由 Owner 决定，本轮不自行进入。
