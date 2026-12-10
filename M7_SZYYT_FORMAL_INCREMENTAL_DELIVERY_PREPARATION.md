# M7_SZYYT_FORMAL_INCREMENTAL_DELIVERY_PREPARATION — SZYYT 正式增量交付准备（隔离）

- 日期: 2026-12-03（`Asia/Shanghai` 今日；`local_today=2026-12-03`，与 DP Task G 投影口径一致）
- 性质: 隔离正式增量交付**准备与验证**（基于正式基线 `20261201-201121-900717` + DP Task G 新 SZYYT 批次重投影），**不正式发布**
- 边界遵守: 未改 `current_run.json`；未更新正式指针；未覆盖正式交付基线/历史归档；未改 Frozen Core；未改 DP 正在开发的 C-Fix2 代码；未扩大代码改造范围；未将隔离投影结果称为正式发布。

---

## 结论速览

| 验收项 | 结果 |
|---|---|
| 输入完整性 | ✅ 12 条输入（11 历史基线 + 1 新 SZYYT 批次），全部就位 |
| 历史保留 | ✅ 基线 573 投影全部保留（0 丢失）；历史 SZYYT 卡不因首页轮换消失 |
| 新事件 / 重复 | ✅ 新增 5 投影（3 可推荐）；0 重复事件；0 跨源 F-id 冲突 |
| 投影 | ✅ rebuild PASS / 12 runs / 638 obs / 578 投影 / 102 recommendable |
| BBC 威尔士 | ✅ INCLUDED / 2027-01-01 20:00 深圳音乐厅二楼演奏大厅 / ticket **UNKNOWN** / 票价 verbatim |
| 新西伯利亚 12-30 | ✅ INCLUDED |
| 谭盾 01-22 | ✅ OUTSIDE_WINDOW（2027-01-22 > 窗止 2027-01-02） |
| 其他城市/来源 | ✅ 不影响（0 非-szyyt 增删） |
| 隔离边界 | ✅ 产物仅在 `._m7_szyyt_formal_incremental_prep/`；正式目录/指针零改动 |
| 结论 | **READY_FOR_DP_REVIEW** |

---

## 1. 输入清单：正式历史输入与新增输入

完整输入集合（12 条，`run_id_conflicts={}` 全部唯一）：

### 1.1 正式历史输入（11 条，来自基线 delivery `20261201-201121-900717` 的 manifest，原封保留路径/来源/证据级）
| # | 来源 | 证据级 | 输入路径（基线的原始归档路径） |
|---|---|---|---|
| 1 | SHOAC | REAL_RUNTIME | `.m7_shoac_integrate_run_20261126_221719\inputs\SHOAC-d1aefda7f15d4d4bb3a4088bbf496f58.ndjson` |
| 2 | meet-in-shanghai | REAL_RUNTIME | `.m6_leyou_detail_formal_20261127\audit\meet-in-shanghai-841f4d269da24eac94ee8963071258a7.ndjson` |
| 3 | anticket | REAL_RUNTIME | `.m7_anticket_integrate_20261127\inputs\anticket-e5cde98b0c8640289a4c9ce79d211d6a.ndjson` |
| 4 | 上海音乐厅 | REAL_RUNTIME | `m4_s5_s1_root_sIVxcE\M4_S3_RUNS\20261124-113544-948074\inputs\_____-ca042fbce7bd45889e2bd77a10afd00e.ndjson` |
| 5 | 北京音乐厅 | REAL_RUNTIME | `m4_s5_s1_root_sIVxcE\M4_S3_RUNS\20261124-113544-948074\inputs\_____-f8893688e4b8419f8efed614cb75a6cb.ndjson` |
| 6 | NCPA | REAL_RUNTIME | `m4_s5_s1_root_sIVxcE\M4_S3_RUNS\20261124-113544-948074\inputs\NCPA-4825e694b8d54bed827e82fc448a9230.ndjson` |
| 7 | szbo | REAL_RUNTIME | `m4_s5_s1_root_sIVxcE\M4_S3_RUNS\20261124-113544-948074\inputs\szbo-6a33e1cb2c43423c8ba0888d10b24ceb.ndjson` |
| 8 | szso | REAL_RUNTIME | `m4_s5_s1_root_sIVxcE\M4_S3_RUNS\20261124-113544-948074\inputs\szso-d8e546d89f7d4b60891698c2a156d9f8.ndjson` |
| 9 | szyyt | REAL_RUNTIME | `m4_s5_s1_root_sIVxcE\M4_S3_RUNS\20261124-113544-948074\inputs\szyyt-e52edf8d377648918cbdf0a025abd492.ndjson` |
| 10 | szyyt | REAL_RUNTIME | `m4_s5_s1_root_sIVxcE\M4_S3_RUNS\20261124-113544-948074\inputs\szyyt-fee84db60d22424abd18b174f69c69dd.ndjson` |
| 11 | cnso | REAL_RUNTIME | `._m7_cnso_schedule_runtime_verify\real-audit\cnso-7a21c6edb5c94f369fcdc28a058e3eee.ndjson` |

### 1.2 新增增量输入（1 条，DP Task G 新 SZYYT 批次）
| 来源 | 证据级 | 输入路径 | run_id | 事件数 |
|---|---|---|---|---|
| szyyt | REAL_RUNTIME | `._m7_g_task_g/audit/szyyt-8aec2ec863a643808bb1ce77d58da895.ndjson` | `8aec2ec863a643808bb1ce77d58da895` | 28 |

- run_id 唯一性（`inspect_inputs` 门禁）：**12/12 unique，duplicates=NONE**，`run_id_conflicts={}`。
- 输入清单快照持久化于 `._m7_szyyt_formal_incremental_prep/input_manifest.json`（12 条，注明 HISTORICAL_BASELINE / NEW_TASK_G_INCREMENT 与 run_id）。

---

## 2. 历史保留核验

- **基线 11 条历史输入路径全部存在且完整**（逐条校验 OK，字节数与基线一致）。
- **全投影级对比核验**（`sqlite_store.rebuild` 于 scratch DB 中分别机建 baseline-only 与 baseline+new，全量 (source,event_id) 比对，见 8 节命令）：
  - baseline-only 投影 = **573**；baseline+new 投影 = **578**。
  - **PROJECTED EVENTS LOST = 0**；**NON-szyyt ADDED = 0**；**NON-szyyt LOST = 0**。
- 结论：历史事件（含 SZYYT 当前首页已轮换下线的旧卡 11-06 古琴/吕思清、11-07 管风琴、11-13 卡蒂雅、11-27/11-29 海之交响/广州交响、01-09 拉赫林等）**全部保留**——因采用「完整历史输入 + 追加新批次」的合并投影模式，未用新快照**替换**旧输入，**不因首页轮换而意外消失**（符合任务「不得用新 SZYYT 快照替换旧输入」要求）。

---

## 3. 新增事件与重复事件核验

### 3.1 新增投影事件（baseline+new 相对 baseline 全投影）
**新增 5 条，均为 szyyt**（其余来源 0 增）：

| event_id | 日期 | 场次 | 可推荐 | 状态 |
|---|---|---|---|---|
| `90b1c8f7e2d4a91a` | 2027-01-01 | BBC威尔士国家交响乐团2027新年音乐会 | ✅ | INCLUDED |
| `dc4ffcfd65d2cb0f` | 2026-12-30 | 俄罗斯新西伯利亚爱乐乐团2027新年音乐会 | ✅ | INCLUDED |
| `7edcdc117b76fa6b` | 2027-01-22 | 深圳交响乐团·谭盾指挥·斯特拉文斯基现代交响乐与协奏曲之夜 | ✅ | OUTSIDE_WINDOW |
| `d9215d40607664b0` | 2026-12-04 | 澳大利亚爵士天后 Simone Waddell「天籁之音」音乐会 | ❌ | 非可推荐（NON_CLASSICAL） |
| `a74374e96bedb936` | 2027-01-16 | 柴可夫斯基《天鹅湖》主题音乐会 | ❌ | 非可推荐（NEEDS_CHECK / scope=None） |

- **3 条新增可推荐** = 任务三项重点（BBC / 新西伯利亚 / 谭盾）精确对应。
- Simone（NON_CLASSICAL）与《天鹅湖》（NEEDS_CHECK、scope=None）被正确排除出 recommendable：**未把爵士/信息不足场次虚增为可推荐**，符合「无证据保持 NEEDS_CHECK / 非古典不纳入」原则。

### 3.2 重复事件
- 投影 CSV 内 `(source,event_id)` 重复 = **0**（`Counter` 校验）。
- 跨源共享 F-id（recommendable 层） = **0**（无事件被多个不同 source 共享同一 event_id）。
- `cross_source_fid_groups`（inspect_inputs 全投影统计）= **7，与基线一致**（输入来源构成未变，且新增为单源 szyyt，不引入新跨源合并）。

---

## 4. M4 投影统计

| 指标 | 基线 20261201 | 本次隔离 | 差值 |
|---|---|---|---|
| runs_rebuilt | 11 | 12 | +1（新 szyyt 批次） |
| observations | 610 | 638 | +28（新 szyyt 观察数） |
| events_projected | 573 | 578 | +5（新增去重后净增） |
| recommendable_rows | 99 | 102 | +3 |
| INCLUDED | 61 | 54 | −7（窗内漂移，见 6 节） |
| OUTSIDE_WINDOW | 38 | 48 | +10（窗内漂移） |
| on_sale_subset | 18 | 15 | −3（窗内漂移） |
| cross_source_fid_groups | 7 | 7 | 0 |
| run_id_conflicts | {} | {} | 0 |
| rebuild | PASS | PASS | – |

- `local_today = 2026-12-03`（本任务采用与 DP Task G 一致的**真实事件城市今日**，非基线的 11-27）→ INCLUDED/OUTSIDE_WINDOW/on_sale 的增减**全部归因于窗口前移 6 天**（见第 6 节），非输入导致。

---

## 5. BBC / 新西伯利亚 / 谭盾 三项重点核验

### 5.1 BBC Wales New Year Concert（2027-01-01 20:00 深圳音乐厅）
投影 CSV 该行（source=szyyt, event_id=`90b1c8f7e2d4a91a`）：
```
event_date=2027-01-01  event_time=20:00  city=深圳  venue=深圳音乐厅  venue_hall=二楼演奏大厅
event_name=交通银行之夜 BBC威尔士国家交响乐团2027新年音乐会
music_scope=CLASSICAL  data_status=VERIFIED
ticket_status=UNKNOWN  ticket_label=票务未知  ticket_saleable=False
is_recommendable=1  recommendation_status=INCLUDED  review_reason=
source_url=https://www.szyyt.com/performance/show_100001108167168.html
ticket_price=1680（VIP）、1480、1280、1080、880、680、480、280元
```
- ✅ **进入投影结果**（is_recommendable=1, INCLUDED）。
- ✅ **ticket_status 保持 UNKNOWN**（未因存在票价表/审批推断 ON_SALE；ticket_label=票务未知、ticket_saleable=False）。
- ✅ **正确场馆/时间/票价**：深圳音乐厅/二楼演奏大厅、20:00、票价=源值 verbatim（非推断）。
- event_id 与 Task G 一致（`90b1c8f7e2d4a91a`），source_url 指向 `show_100001108167168.html`。

### 5.2 俄罗斯新西伯利亚爱乐乐团（2026-12-30 19:30 深圳音乐厅二楼演奏大厅）
- recommendable=1，**INCLUDED**（12-30 ∈ 窗 [12-03, 01-02]）✅
- CLASSICAL / VERIFIED / UNKNOWN / 票价=源值 verbatim（`680（VIP）、580、480、380、280、180元`）。

### 5.3 谭盾指挥（2027-01-22 20:00 深圳音乐厅演奏大厅）
- recommendable=1，**OUTSIDE_WINDOW**（2027-01-22 > 窗止 2027-01-02）✅
- 判定依据当前推荐窗口规则 `today <= event_date <= today+30`（见 `recommendation_filter.py:219`）；当前不应入窗内 → 状态**正确**。

---

## 6. 与正式基线的差异

### 6.1 可推荐行级（最严格）
- 基线 99 条 recommendable **全部保留**（`in baseline not new = 0`）。
- 新增**仅 3 条**（BBC / 新西伯利亚 / 谭盾），全部为 szyyt。
- **其他来源 recommendable 计数全部不变**：NCPA 29、SHOAC 16、anticket 3、cnso 3、meet-in-shanghai 9、szbo 2、szso 6、上海音乐厅 4、北京音乐厅 3 → **0 变化**（仅 szyyt 24→27）。

### 6.2 状态变化（21 条，全为窗口前移漂移，非输入导致）
> 本节为**行级核对修正**（M7_SZYYT_FORMAL_INCREMENTAL_DELIVERY_PREP_FIX）：原稿误记 INCLUDED→OUTSIDE_WINDOW=14、OUTSIDE_WINDOW→INCLUDED=7。按隔离投影 CSV 与基线 `20261201-201121-900717` **逐行比对**（`(source,event_id)` 键，公共 99 行）实得 **15 / 6**，总数仍为 21 不变。§4 / §10 的 54 / 48 与 CSV 一致，**正确**。
- **INCLUDED → OUTSIDE_WINDOW（15 条）**：event_date 均在 **2026-11-27…11-30**（如海之交响 11-27、魔笛 11-27/28/29、柴可夫斯基之夜 11-30、广州交响 11-29 等）→ 基线窗 [11-27,12-27] 内、新窗 [12-03,01-02] 前 → 正确移出。
- **OUTSIDE_WINDOW → INCLUDED（6 条）**：event_date 均在 **2026-12-28…01-01**（圣彼得堡 12-28、上海/音乐厅新年音乐会 12-31、花样年华 01-01 等）→ 进入新窗 → 正确移入。
- **0 条**状态变化可归因于新 SZYYT 输入（新增三条为纯新增行，非状态改变）。

### 6.3 城市维度
- 上海/北京/深圳的 INCLUDED↔OUTSIDE_WINDOW 变化为窗口前移在所有城市的均匀体现；深圳 INCLUDED 10→9 亦是窗漂移（海之交响 11-27 移出，新西伯利亚 12-30 / BBC 01-01 移入后净变）。**无任何城市因本输入异常变化。**

### 6.4 综述
差异 = ①新增 3 条 szyyt 推荐（BBC/新西伯利亚/谭盾，Task G 目标）；②窗口前移 6 天导致的 21 条状态漂移。
**不含**任何字段/规则/其他来源变化；`F-id / 跨源匹配 / display fold` 无异常（见 §7）。

### 6.5 状态统计核对与交付自审（M7_SZYYT_FORMAL_INCREMENTAL_DELIVERY_PREP_FIX 增补）

**核对触发**：原稿 §4 最终统计（INCLUDED=54 / OUTSIDE_WINDOW=48）与 §6.2 列出的状态变化（14+7，且新增 3 条为 2 INCLUDED / 1 OUTSIDE_WINDOW）推导结果（56 / 46）不一致。

**核对方式（只读，不重抓 / 不改 Adapter / 不改规则 / 不改 Frozen / 不发布）**：
- 直接读取隔离投影 `._m7_szyyt_formal_incremental_prep/projection/m4_s3_recommendations.csv`（102 行 recommendable；`run_isolated_projection.py` 显式 `today=2026-12-03` 产出），与正式基线 `M4_S3_RUNS/20261201-201121-900717/m4_s3_recommendations.csv`（99 行）按 `(source,event_id)` 键逐行比对。

**核对结果（CSV 为唯一事实源，已于 §6.2 修正）**：

| 项 | 原稿 §6.2 | CSV 实值 | 判定 |
|---|---|---|---|
| INCLUDED → OUTSIDE_WINDOW | 14 条 | **15 条**（11-27×4、11-28×5、11-29×5、11-30×1） | ✗ 修正 |
| OUTSIDE_WINDOW → INCLUDED | 7 条 | **6 条**（12-28×1、12-31×3、01-01×2） | ✗ 修正 |
| 状态变化总数 | 21 条 | 21 条（15+6） | ✓ 保持不变 |
| 新增可推荐 3 条 | 2 INCLUDED / 1 OUTSIDE_WINDOW | BBC(90b1…) INCLUDED、新西伯利亚(dc4f…) INCLUDED、谭盾(7edc…) OUTSIDE_WINDOW | ✓ 准确 |
| 最终 INCLUDED | 56（推导） | **54** = 61 − 15 + 6 + 2 | ✓ §4 / §10 正确 |
| 最终 OUTSIDE_WINDOW | 46（推导） | **48** = 38 + 15 − 6 + 1 | ✓ §4 / §10 正确 |

**差异归属**：§4 表格、§10 结论（54 / 48）与 CSV **完全一致，正确**。不一致仅源于 §6.2 原稿的 14 / 7 拆分错误（总数 21 本就正确）。按实际数据复核后 54 / 48 的代数成立——因此**不是**「§4 错需改数据以匹配 56 / 46」，而是 §6.2 拆分计数记错；已按 CSV 修正为 15 / 6。**数据未被改动以迁就任何推导**；CSV 与基线的 102 / 99 行内容保持原样。

**交付前自审结论**：
- **输入保留**：§2 全投影对比 573→578，PROJECTED LOST=0、NON-szyyt ADDED/LOST=0，12/12 输入路径与 run_id 唯一（`run_id_conflicts={}`）——输入完整、历史全保留。
- **投影数量**：12 runs / 638 obs / 578 投影 / 102 recommendable，rebuild PASS；CSV 102 行、22 列，`(source,event_id)` 重复 0、跨源共享 F-id 0。
- **状态分布**：INCLUDED=54 / OUTSIDE_WINDOW=48，全部窗口前移漂移可逐条归属（§6.5 表 + §6.2 日期区间），无归因输入。
- **BBC 票务 UNKNOWN**：§5.1 行 `ticket_status=UNKNOWN / ticket_label=票务未知 / ticket_saleable=False`，未因票价表/审批抬高为 ON_SALE——如实保持。
- **正式发布边界**：产物仅在 `._m7_szyyt_formal_incremental_prep/`；`M4_S3_CURRENT/current_run.json` 与 `M4_S3_RUNS/20261201-201121-900717/*` mtime 均未变（2026-12-01 20:11）；未执行 publish、未移指针、未改 Frozen Core —— 符合「不发布」。本增补仅改本报告文字（§6.2 / 新增 §6.5），零代码 / 零数据改动。

---

## 7. F-id、跨源匹配与 M4 display fold 检查

- **F-id（event_id）**：投影 CSV 无重复、无跨源共享冲突；`cross_source_fid_groups=7` 与基线一致。
- **跨源匹配**：输入来源构成未变（新增为单源 szyyt），未引入任何新跨源合并；`cross_source_matching` 相关测试通过（见 §8）。
- **M4 display fold**：该 fold 工具（`fold_m4_s3_cross_source_display.py`）针对的是**广州第一方跨源（GSO×星海）展示去重**，且依赖 cross-source sidecar；本交付基线 + 增量由**上海/北京/深圳来源**构成（GSO/Xinghai 尚不在正式交付中），且 `cross_source_fid_groups=7` 与基线一致 → **不存在新的跨源展示折叠场景，fold 对本组成 N/A（无异常可产生）**。相关折叠测试均通过。

---

## 8. 运行命令、输出路径与测试结果

### 8.1 隔离投影运行
- 驱动：`._m7_szyyt_formal_incremental_prep/run_isolated_projection.py`（复用 `run_m4_s3_recommendations.run()` 原样，显式 `today=date(2026,12,3)`）。
- 命令：
  ```
  python ._m7_szyyt_formal_incremental_prep/run_isolated_projection.py
  ```
- 输出：`._m7_szyyt_formal_incremental_prep/projection/m4_s3_recommendations.csv` + `m4_s3_manifest.json`
  （CSV 117,855 B / 102 行 / 22 列；manifest 3,581 B）。

### 8.2 全投影覆盖核验
- 脚本：`._m7_szyyt_formal_incremental_prep/verify_projected_coverage.py`（scratch SQLite 分别 rebuild baseline-only 与 baseline+new，比对全量投影）：
  - 结果：573 → 578；**projected lost=0，non-szyyt added=0，non-szyyt lost=0，szyyt added=5**。

### 8.3 输入清单快照
- `._m7_szyyt_formal_incremental_prep/input_manifest.json`（12 条输入持久化记录）。

### 8.4 测试结果
- 命令：`python -m pytest <M4/read-path/szyyt/cross-source 相关 8 个测试文件>`
- 结果：**129 passed / 1 skipped**；**1 既有失败** `test_m4_s4_s2_read_current.py::test_success_via_frozen_publisher` —— 为仓库**既有、范围外**的 frozen_publisher 已知失败（memory 中多次记录的「1 既有失败 test_success_via_frozen_publisher」，非本次引入，且不涉及本投影链路）。覆盖含：`test_m4_s2_read_path`、`test_m4_s3_cross_source_read_current`、`test_m4_s4_s1_publish`、`test_m4_s4_s2_read_current`、`test_phase2_szyyt_e2e`、`test_szyyt_adapter`、`test_fold_m4_s3_cross_source_display`、`test_cross_source_matching`。另单独 `test_m4_s3_recommendation_filter + test_attach_same_event_hints_m4_s3_current` = **28 passed**。

### 8.5 隔离边界（正式未动）
- `M4_S3_CURRENT/current_run.json` mtime `2026-12-01 20:11`（未动）
- `M4_S3_RUNS/20261201-201121-900717/{m4_s3_recommendations.csv,m4_s3_manifest.json}` mtime `2026-12-01 20:11`（未动）
- 未执行 `publish_m4_s3_current.py`；未移动发布指针。

---

## 9. 未解决问题及风险

1. **窗口口径说明（非缺陷）**：本隔离 prep 采用 `local_today=2026-12-03`（真实事件城市今日，与 DP Task G 一致），而正式基线为 `2026-11-27`。二者「同日域内 INCLUDED/OUTSIDE_WINDOW/on_sale」计数不可直接横向等同，须按窗口前移解释（§6 已逐条归属）。若 DP 希望与基线同窗对比，可另以 `today=2026-11-27` 重投放一次；本 prep 保持 12-03 以对齐 Task G 并反映真实当前。
2. **SZYYT Discovery 面=当前推广卡（非全目录）**：新增批次仅代表官网当前推广位场次；虽本次采用「历史输入合并投影」保留了旧卡，但**源端 Discovery 完整性仍非全目录**（未来可能仍有未在推广位展现的场次遗漏窗口）。这是 SZYYT 来源既有特性，非本次引入，正式交付决策时应知悉。
3. **《天鹅湖》(01-16) 为 NEEDS_CHECK**：source 端该记录 `music_scope=None / data_status=NEEDS_CHECK`，故未入 recommendable。是否补正属源端/分类器层事项，超出本增量交付范围（本任务不改分类）。
4. **既有 frozen_publisher 测试失败**：范围外既有项，与本次隔离投影无关；DP 独立审查时可忽略或另行处理。

---

## 10. 结论：**READY_FOR_DP_REVIEW**

基于正式基线 `20261201-201121-900717` 的 11 条历史输入 + DP Task G 新 SZYYT 批次（run_id `8aec2ec863a643808bb1ce77d58da895`，28 事件）的**隔离正式增量投影准备完成且验证通过**：

- 历史输入与投影**全保留**，新批次作为增量追加未被替换；
- 新投影 **+5 szyyt（推荐 +3：BBC INCLUDED / 新西伯利亚 INCLUDED / 谭盾 OUTSIDE_WINDOW）**，BBC 票态**保持 UNKNOWN**、场馆/时间/票价 verbatim 正确；
- 无重复、无跨源 F-id 冲突、`cross_source_fid_groups=7` 不变、其他城市/来源 0 影响；
- `local_today=2026-12-03` 下 INCLUDED/OUTSIDE_WINDOW 变化可完全归因于 30 天窗前移（非输入）；
- 产物全部位于隔离目录 `._m7_szyyt_formal_incremental_prep/`，正式目录 / `current_run.json` / 发布指针**零改动**；
- 测试 129 passed / 1 既有 frozen_publisher 失败（范围外）/ 1 skipped。
- **统计倒修**（PREP_FIX）：§6.2 状态变化拆分已按 CSV 逐行核正为 **15 / 6**（原 14 / 7），§4 / §10 的 INCLUDED=54 / OUTSIDE_WINDOW=48 与 CSV 一致不变；详见 §6.5 核对与自审。本次增补仅改本报告文字，零代码 / 零数据 / 零指针改动。

**本任务完成即暂停；未自行发布；未修改正式指针；等待 DP 独立审查。**
