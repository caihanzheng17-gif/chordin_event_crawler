# M7 Verbier Festival 正式 Runtime 与 M4 消费验证

**交付日期**: 2026-12-01 · **状态**: 完成,未发布(不碰 `current_run.json`)

本工作承接 M7 Wu B2(真实 fixture + 端到端 + 最小 verbier 采集器),将 Verbier 从「隔离验证脚本」升级为**独立正式单来源 Runtime**,并完成 M4 正式入口消费验证(单独输入 + 与 10 个正式输入合并 + SZYYT 只读跨源核对)。

关键结论一屏:

| 验收项 | 结果 |
|---|---|
| 是否可通过正式 Runtime 独立运行 Verbier | **是**(独立于 Wu,不依赖 Wu 先跑) |
| 27 场是否可被 M4 正式入口消费 | **是**(REAL_RUNTIME 输入) |
| 27 场进入事件投影? | **是,27/27 全进**(observations 620 / events_projected 583 合并口径) |
| 多少进入推荐 CSV? | **0**(CSV 仅表头) |
| 未进入推荐原因 | 27 场全 `NEEDS_CHECK`(英文节目→classifier 恒 None→validate NEEDS_CHECK→is_recommendable=0),且票务恒 UNKNOWN |
| Wu B1 dispatch 是否接入自动运行链路 | **否**(独立 Runtime 已满足,独立更清晰;不强行接线) |
| 影响后续正式发布的实际阻碍 | **无代码阻碍**;仅在「英文节目→推荐」与「窗内/票务」上有产品级限制 |

---

## 1. 旧隔离 Runtime 与正式 Runtime 的差异

| 维度 | 旧(B2,`_m7_vbs_verify_*`) | 新(正式,`scripts/run_verbier_festival.py`) |
|---|---|---|
| fetch 接缝 | 内联 `--real` 分支 | `_LiveFetch` / `_OfflineFixture` 类 + `fetch_programme(url)` 方法(对齐 `run_cpo.py`) |
| source_url | 每次运行传参 | 模块常量 `SOURCE_URL = https://www.verbierfestivalshenzhen.com/en/news/index-95.html`(正式/离线共用真实 URL) |
| 三态终止 | 简化异常→abort | 对齐 `run_szyyt.py` 三态:State A(append 前失败→`finish("full_failure",0,page_errors≥1)`)/ State B(append 中失败→`abort_close()` 不 finish)/ State C(`ok_with_output`/`ok_zero`/`partial_failure`,events_emitted=真实计数) |
| page_errors | 无 | 采集器返回 (events, failures),失败不伪造进 run_meta |
| app_version | `run_verbier_festival@b2` | `run_verbier_festival@m7` |
| 解析器 | 同 | **未变**(`sources/verbier_festival.py` 逻辑原样) |
| NDJSON 兼容 | 标准 | 标准(行为一致,M4 可直接作为输入) |

**核心**: 解析逻辑零改动;差异集中在「运行时接缝 / 三态终止 / app_version」对齐项目正式来源惯例,使 Verbier 能以与 `run_cpo.py` 相同的正式身份独立产出 NDJSON。

## 2. 改动文件与用途

| 文件 | 改动 | 用途 |
|---|---|---|
| `scripts/run_verbier_festival.py` | **重写** | 正式 Runtime(三态终止 + fetch 接缝 + 真实 URL),对齐 run_cpo/run_szyyt |
| `chordin_event_crawler/sources/verbier_festival.py` | 仅 docstring 范围注 | 标注已从 B2 验证能力升级为正式 Runtime 数据源;解析器零逻辑改动 |
| `chordin_event_crawler/tests/test_verbier_festival.py` | +2 测试(json 导入追加) | ①正式 Runtime→M4 入口消费(27/27/0) ②独立于 Wu 的无耦合验证 |
| `chordin_event_crawler/tests/test_wu_b2_real_dispatch.py` | B2 新增(未改) | Wu B1 dispatch 回归 |
| fixtures: `verbier_festival/programme_2027.html` 等 | B2 新增(未改) | 与实时字节一致的真实页面 |

未改:`models/event.py` `pipeline/dedup.py` `validate.py` `identity.py` `event_diff.py` `event_lifecycle.py` `quality_flags.py`(Frozen Core)、`run_wu_promotion.py`、推荐规则、`current_run.json`。

## 3. OFFLINE / REAL 结果

两个模式各产出一份正式 NDJSON,均 27 事件 / 0 page_error / rebuild OK,event_id 集合完全一致(`set(offline)==set(real)`)。

- **OFFLINE**: `._m7_vbs_formal_offline/verbier_festival-e4066400….ndjson`(fixture program,字节=实时)run_meta `outcome=ok_with_output, events_emitted=27, page_errors=0`
- **REAL**: `._m7_vbs_formal_real/verbier_festival-71654da9….ndjson`(实时抓取 `https://www.verbierfestivalshenzhen.com/en/news/index-95.html` 成功)同等 27/27/0

两者皆为 M4 兼容标准 NDJSON(`run_header` 带 `source=verbier_festival` + 27 event 行 + `run_meta`)。事件字段抽查:city=深圳, venue=深圳音乐厅/安托山公共文化中心音乐厅, source=verbier_festival, source_url=真实 URL, **ticket_status=UNKNOWN, data_status=NEEDS_CHECK, music_scope=None**。

## 4. Wu B1 dispatch vs Verbier 架构决策

**决策: Verber 保持独立正式来源;不把 `dispatch_related_links` 接入 `run_wu_promotion.py` 自动运行链。**

理由(B2 实证 + 本工作验证):
- Verbier 已有自己的正式 Runtime,直接抓自己页面产出标准 NDJSON,零递归、零额外写。独立来源责任边界清晰:source=verbier_festival(非 wu),source_url=真实节日页,B1 仅作「发现线索」。
- `dispatch_related_links` 是库函数层的能力(单测覆盖),`run_wu_promotion.py` 从不调用它,接入需证明**增量价值**;此处独立 Runtime 已完整满足「逐场事件带正确归属」需求,强行接入自动 dispatch 反而引入「Wu 先跑才采」「未登记 host 不采」的耦合与不确定性,无收益。
- 责任划分(最终架构):
  - **Wu(`run_wu_promotion.py`)**: 公告/新闻/链接发现层。
  - **related_sources / dispatch**: 可复用发现→外部 host 的库能力(B2 验证其正确性),作为**独立来源的导入线索**,不做递归自动采集。
  - **Verbier(`run_verbier_festival.py`)**: 独立逐场事件采集与归属,与 Wu 无运行依赖。
  - 未登记 host / 二级 verbierfestival.com 版式: 不采集(边界内)。

## 5. M4 单独输入(场景 A)

命令等价 `--input verbier_festival=REAL_RUNTIME=._m7_vbs_formal_real/verbier_festival-71654da9….ndjson`,输出 `._m7_vbs_m4single/`:

- `rebuild`: **PASS**
- `run_id_conflicts`: `{}`
- `observations`: **27** · `events_projected`: **27** · `recommendable_rows`: **0**
- `m4_s3_recommendations.csv`: **仅表头**(0 推荐行)
- `m4_s3_manifest.json`: `runs_rebuilt=1, cross_source_fid_groups=0, status_counts={}, on_sale_subset_count=0`

**单源口径: 27 场全部投影,0 场进入推荐 CSV**(全 NEEDS_CHECK→is_recommendable=0)。

## 6. M4 与 10 个正式输入合并(场景 B)

在当前正式交付 `20261127-231338-240598` 的 10 个输入(SHOAC / meet-in-shanghai / anticket / 上海音乐厅 / 北京音乐厅 / NCPA / szbo / szso / szyyt / szyyt)+ verbier REAL_RUNTIME,输出 `._m7_vbs_m4combined/`:

| 指标 | 基线(10 输入) | +verbier(11 输入) | Δ |
|---|---|---|---|
| run_id_conflicts | — | `{}` | 0 冲突 |
| observations | 593 | **620** | +27 |
| events_projected | 556 | **583** | +27 |
| recommendable_rows | 96 | **96** | 0(verbier 加 0) |
| cross_source_fid_groups | 7 | 7 | 0(verbier 无跨源 F-id 组) |
| status_counts | 38/58 | 49 OUTSIDE_WINDOW / 47 INCLUDED | 因 `today=2026-12-01` 窗移动,非 verbier 数据效应 |

- 27 场 verbier 全部进入合并投影,`recommendable_rows` **保持 96 不变**(verber 无一条 recommendable)。
- `status_counts` 变化是 `today` 从交付日 2026-11-27 移到本工作日 2026-12-01 造成的 30 天窗移动(同类 INCLUDED 落到窗外的重分类),**与 verbier 无关**(verbier 事件不入推荐,不参与 status_counts)。

## 7. 27 场投影 / 推荐 / CSV 结果

对合并投影重建后的 SQLite 查询(`join observations`):

- **进投影**: 27/27,全部 `source=verbier_festival`,`music_scope=None`,`data_status=NEEDS_CHECK`,`is_recommendable=0`。
- **进推荐 CSV**: 0/27(full_chain CSV 96 行,verbier 0 行前已证)。
- **单场清单**(投影全表,2027-02-09…18,深圳音乐厅 / 安托山公共文化中心音乐厅),见 §8 后表。
- **未进入推荐的原因**: verbier 页面节目/演出者/标题全英文;`classify.classify()` 的关键词集(`CLASSICAL_COMPOSERS` 巴赫/莫扎特/贝多芬…、FORM_WORDS、INSTRUMENTS)为**中文**文本模式 → 无英文名命中 → `music_scope=None` → `validate()` 首分支置 `data_status=NEEDS_CHECK` → `is_recommendable=0`。此为**如实、预期**结果(与 CPO 季节卡英文缺失时分一致),**未改 classifier / 推荐规则 / 票务状态**。票务恒 UNKNOWN(页面无售票态,不推断)。

## 8. SZYYT 跨源只读核对(场景 C,不改 dedup / 不自动合并 / 不改 F-id)

- **同场馆(≠同场)**: szyyt 在 深圳音乐厅共 **30** 场(2026-11-06…2027-07-09),**无一落在 verbier 窗口 2027-02-09…18**;szyyt 该窗口完全为空(最近 2027-01-31 / 2027-03-05)。
- **跨源碰撞**: 相同 `(date, start_time, venue)` 的跨源同场 = **0**。
- **cross_source_fid_groups**: 合并后仍 **7**(与基线一致)→ verbier 27 个 F-id 未与任何源构成跨源指纹组。
- 结论: verbier 与 szyyt 同用 深圳音乐厅 规范名,但无时间重叠 → **不触发任何 dedup/identity/匹配**,不自动合并,不改 F-id。待 szyyt 挂出 2027-02 场次后才可能成为跨源候选(届时只报告不合并)。

27 场投影全表(scope=None / NEEDS_CHECK / recommendable=0 共 27 场):
- 深圳音乐厅: 02-09 Opening:National Treasures · 02-10 Abduraimov / Shao Ziyu / David Garrett “Immortal” · 02-11 Grieg&Saint-Saëns / Mozart-Bruch-Mendelssohn · 02-12 Bell&Denk / Marc André / Rachmaninoff&Dvořák · 02-13 Ferrandez / Beethoven&Schumann · 02-14 Kang&Debargue / Valentine’s(22:30,无 venue/price) · 02-15 Romantic Poems / A Radiant Night · 02-16 Shostakovich&Fauré / Tamestit / Mendelssohn&Schubert · 02-17 Zhao Jing / Yuja Wang&Bouchkov · 02-18 Babayan / Closing:Echoes of Centuries
- 安托山公共文化中心音乐厅: 02-11 Lugansky · 02-13 Debargue · 02-14 Denk · 02-15 Rudenko · 02-17 “The Singing Cello” Maisky&Quentin
- (不计 venue=None 的 Valentine 盲盒=1)

## 9. 测试 / 回归 / 全量套件

- **定向**: `test_verbier_festival.py`(5)+ `test_wu_b2_real_dispatch.py`(3)+ `test_cpo.py`(21)= **29 passed**。
- **全量**: `chordin_event_crawler/tests` → **1553 passed, 3 skipped, 2 failed**。
- 2 个失败均**既有、范围外**,与本次改动无关(两测试均不 import 任何 verbier 代码/文件):
  - `test_m4_s4_s2_read_current.py::test_success_via_frozen_publisher` — 历史纪录的 frozen_publisher 既有失败(M6/M7 多次交付均存在)。
  - `test_source_provenance.py::test_ncpa_carries_verified_concert_hall_url` — 断言旧的 `ycxm/` 来源 URL,而 M6 来源链接修复已把 NCPA source_url 改为 `ycgp_220/`(官方栏目,HTTP 200);该单测仍测旧形态,属 M6 修复后未同步的既有测试(非本次引入)。
- 本次新增测试零失败;未改 Frozen Core;未启动 Poly/龙岗;未开发 verbierfestival.com 第二版式。

## 10. 未完成项与原因

| 项 | 状态/原因 |
|---|---|
| 自动 dispatch 接入 run_wu_promotion.py | **不做**(决策,§4:独立 Runtime 已满足;强行接线无增量价值) |
| verbierfestival.com 二级页版式解析器 | 不做(B2 边界:仅正式 verbierfestivalshenzhen.com 版式) |
| 27 场进入推荐 CSV | 产品级限制(英文节目→恒 NEEDS_CHECK→不推荐,票务恒 UNKNOWN);不改规则强制纳入 |
| 正式交付发布 / 切 current_run 指针 | **未做**(任务边界:不发布交付) |
| Poly / 龙岗来源 | 未做(边界) |
| Valentine 盲盒(02-14 22:30,无 venue/price) | 保留 None 如实不臆造 |

## 11. 正式交付所需的输入配置补充

**零新增配置**: verbier 已产出标准 NDJSON,接入正式 M4 交付只需在输入列表追加一条:

```
--input verbier_festival=REAL_RUNTIME=.<verbier_festival-*.ndjson>
```

(即把本工作 `._m7_vbs_formal_real/verbier_festival-71654da9….ndjson` 或其后续正式 run NDJSON 投入 `run_m4_s3_recommendations.py` 输入。)

注意事项(供正式交付决策参考,非代码阻碍):
1. **窗内性**: 以 2026-12-01 为准,2027-02-09…18 在 30 天窗外;正式交付如需 INCLUDED 需在接近 2027-02 的今天重跑,届时 27 场仍因英文节目恒 NEEDS_CHECK 不入推荐——要进推荐须产品立项(中文/结构化节目或窗口/票务语义),**不改规则不发版**。
2. **票务**: 页面无售票态,恒 UNKNOWN,不影响投影但影响可售性呈现。

---

## 12. 最新正式交付基线（20261201-201121-900717）合并验证

> 补齐 §10 中"正式交付发布后的最后一项验收"：以**当前最新正式交付**为基线，追加 Verbier REAL_RUNTIME，完成一次只读性质的 M4 合并验证。此前 §6 用的是旧 10 输入基线；本次覆盖当前 11 输入正式基线。

### 12.1 基线输入（11 个，全部 `REAL_RUNTIME`）及 Verbier 输入实际路径

基线取自当前正式交付 `M4_S3_RUNS/20261201-201121-900717/m4_s3_manifest.json`（11 个正式输入）：
| # | source | evidence | 输入路径 |
|---|---|---|---|
| 1 | SHOAC | REAL_RUNTIME | `.m7_shoac_integrate_run_20261126_221719/inputs/SHOAC-d1aefda7f15d4d4bb3a4088bbf496f58.ndjson` |
| 2 | meet-in-shanghai | REAL_RUNTIME | `.m6_leyou_detail_formal_20261127/audit/meet-in-shanghai-841f4d269da24eac94ee8963071258a7.ndjson` |
| 3 | anticket | REAL_RUNTIME | `.m7_anticket_integrate_20261127/inputs/anticket-e5cde98b0c8640289a4c9ce79d211d6a.ndjson` |
| 4 | 上海音乐厅 | REAL_RUNTIME | `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261124-113544-948074/inputs/_____-ca042fbce7bd45889e2bd77a10afd00e.ndjson` |
| 5 | 北京音乐厅 | REAL_RUNTIME | `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261124-113544-948074/inputs/_____-f8893688e4b8419f8efed614cb75a6cb.ndjson` |
| 6 | NCPA | REAL_RUNTIME | `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261124-113544-948074/inputs/NCPA-4825e694b8d54bed827e82fc448a9230.ndjson` |
| 7 | szbo | REAL_RUNTIME | `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261124-113544-948074/inputs/szbo-6a33e1cb2c43423c8ba0888d10b24ceb.ndjson` |
| 8 | szso | REAL_RUNTIME | `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261124-113544-948074/inputs/szso-d8e546d89f7d4b60891698c2a156d9f8.ndjson` |
| 9 | szyyt | REAL_RUNTIME | `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261124-113544-948074/inputs/szyyt-e52edf8d377648918cbdf0a025abd492.ndjson` |
| 10 | szyyt | REAL_RUNTIME | `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261124-113544-948074/inputs/szyyt-fee84db60d22424abd18b174f69c69dd.ndjson` |
| 11 | cnso | REAL_RUNTIME | `._m7_cnso_schedule_runtime_verify/real-audit/cnso-7a21c6edb5c94f369fcdc28a058e3eee.ndjson` |

Verbier 追加输入（实际文件，`REAL_RUNTIME`）：
```
._m7_vbs_formal_real/verbier_festival-71654da939ca4b8383dbd38864d2c0ee.ndjson   (source=verbier_festival, 27 events)
```
run_id=`71654da939ca4b8383dbd38864d2c0ee`；结构与正式基线相同（run_header + event 行 + run_meta），可直接被正式入口消费。

### 12.2 M4 实际执行命令

通过 `scripts/run_m4_s3_recommendations.run()` 正式入口，显式追加第 12 个输入（11 个正式基线 + Verbier），`today=2026-11-27`（与正式交付一致的窗口基线），输出到独立目录 `._m7_vbs_m4latest/`：

```
run([ <11 个正式输入>, <verifier verbier_festival=REAL_RUNTIME=._m7_vbs_formal_real/verbier_festival-71654da9….ndjson> ],
    output_dir=._m7_vbs_m4latest/with12, today=2026-11-27)
```

（等价 CLI：在正式 11 输入基础上追加 `--input verbier_festival=REAL_RUNTIME=._m7_vbs_formal_real/verbier_festival-71654da939ca4b8383dbd38864d2c0ee.ndjson`。）

### 12.3 rebuild 状态与 run_id_conflicts

```
BASELINE 11:  rebuild=PASS  run_id_conflicts={}
MERGE 12:     rebuild=PASS  run_id_conflicts={}  cross_source_fid_groups=7
```

### 12.4 合并前后统计（observations / projected / recommendable / INCLUDED）

| 指标 | 当前正式基线(11) | 加入 Verbier 后(12) | 预期 | 结果 |
|---|---|---:|---:|---|
| inputs | 11 | **12** | 12 | ✅ |
| observations | 610 | **637** | 637 | ✅ |
| events_projected | 573 | **600** | 600 | ✅ |
| recommendable_rows | 99 | **99** | 99 | ✅ |
| INCLUDED | 61 | **61** | 61 | ✅ |
| status_counts | 38 OW / 61 INCL | **38 OW / 61 INCL** | — | ✅（一致） |

- **Verbier 27 场全部进入事件投影**（573→600，+27），来源归属仍为 `verbier_festival`（投影后 27 场 source=verbier_festival）。
- **原 99 条 recommendable 与 61 条 INCLUDED 无一变化**。

### 12.5 上海 / 北京 / 深圳原 61 条 INCLUDED 一致性核验

合并后 CSV 与正式交付逐条对比（INCLUDED 口径，按地区）：
| 地区 | 正式交付(20261201) | 加入 Verbier 后 | 变化 |
|---|---|---|---|
| 上海 | 21 | **21** | 0 |
| 北京 | 30 | **30** | 0 |
| 深圳 | 10 | **10** | 0 |
| **合计 INCLUDED** | **61** | **61** | 0 |

- 原 **99 条 recommendable 身份签名**（event_id + date + time + source + event_name）在合并后与正式交付**逐条一致，0 missing / 0 extra / 完全相等**；`recommendation_status` 逐行亦一致。
- **未因 Verbier 的 27 条英文节目数据改变任何其他来源的推荐判断**。
- 对比基于相同的正式交付日期、窗口(`today=2026-11-27`、30 天)与输入，避免把窗口变化误判为来源影响（窗口与正式交付完全一致，故 OW/INCLUDED 状态可比）。

### 12.6 Verbier 27 场投影与推荐状态

从合并输入重建投影（`sqlite_store.rebuild`，12 输入）：
```
Verbier projected: 27
  data_status    NEEDS_CHECK : 27/27
  music_scope    None        : 27/27
  is_recommendable=0         : 27/27
  ticket_status  UNKNOWN     : 27/27
Verbier 推荐 CSV 行数 : 0
```
- 27 场全部 `NEEDS_CHECK`、`music_scope=None`、`is_recommendable=0`、`ticket_status=UNKNOWN`（与 §7/§10 结论一致）。
- 推荐 CSV 中 `source=verbier_festival` 行数 **0**。
- 未修改 classifier / validate / 推荐规则 / 票务状态。

### 12.7 数据完整性与跨源核对

- 合并投影 **600 场**，**重复 event_id = 0**。
- **0 个事件被多个来源共享 event_id**（无错误跨源合并/身份塌缩）；Verbier 17/27 场无一条与其它来源碰撞。
- `cross_source_fid_groups = 7`，与正式交付及此前场景一致；**未重启 SZYYT 跨源审计**（此前 0 碰撞结论保留）。

### 12.8 实际输出目录与关键产物

独立验证目录 `._m7_vbs_m4latest/`：
- `baseline11/m4_s3_manifest.json` + `m4_s3_recommendations.csv`（重建 11 输入基线）
- `with12/m4_s3_manifest.json` + `m4_s3_recommendations.csv`（11+Verbier 合并）
- `baseline11_manifest.json` / `with12_manifest.json`（存档 manifest）

### 12.9 最终验收结论

**PASS。** 满足全部完成标准：
- ✅ 最新 11 输入正式基线被正确读取（来自 `20261201-201121-900717`）。
- ✅ 加入 Verbier 后共 **12 输入**。
- ✅ M4 `rebuild=PASS`。
- ✅ 无 `run_id_conflicts`。
- ✅ Verbier **27 场全部投影**（573→600，来源归属 verbier_festival）。
- ✅ 原 **99 recommendable / 61 INCLUDED 无非预期变化**（身份逐条一致）。
- ✅ 零生产代码改动（Frozen Core / run_wu_promotion / dedup / identity / 各来源均未改）。
- ✅ 未发布正式交付、未切换 `current_run.json` 指针（指针仍为 `20261201-201121-900717`）。

---

*本报告与独立验证目录 `._m7_vbs_formal_offline/` `._m7_vbs_formal_real/` `._m7_vbs_m4single/` `._m7_vbs_m4combined/` `._m7_vbs_m4latest/` 一并留存；本次为只读合并验证，未触碰任何正式交付路径。*
