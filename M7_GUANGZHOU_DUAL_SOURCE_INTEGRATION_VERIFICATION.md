# M7_GUANGZHOU_DUAL_SOURCE_INTEGRATION_VERIFICATION — 广州 GSO 与星海音乐厅多源主链集成验证

- 日期: 2026-12-02（today=2026-12-02, Asia/Shanghai; 各 run 均用显式 --today 保证确定性）
- 类型: 多源主链集成验证（隔离，不发布）
- 报告范围: Task 1 正式入口核查 / Task 2 双源集成 / Task 3 多源 M4 验证 / 跨来源重叠 / READY_FOR_DELIVERY 判定
- 边界遵守: **未发布**、未改 `current_run.json`、未覆盖历史归档、未改 Frozen/推荐/分类器/票态/identity/dedup/CITY_TZ/城市归一、未重写 GSO/星海 Adapter、共用既有多源入口（无平行 Runtime）

---

## 0. 结论速览

| 判定项 | 结果 |
|---|---|
| 两源能否纳入现有多源 Runtime | ✅ **能**（经既有多源入口 `run_m4_s3_recommendations --input 多源`，零 Frozen 改动） |
| 隔离多源运行 | ✅ PASS（rebuild PASS、0 run_id_conflicts） |
| M4 消费 | ✅ 66 观察→65 投影→49 可推荐→13 INCLUDED / on_sale 11 |
| 跨来源重叠 | ⚠️ **16 场 GSO↔星海同一天同场地（星海音乐厅）实为同一场**，精确 F-id 仅合并 1 场，**14 场产生重复推荐** |
| 身份/字段/票态问题 | ⚠️ 有：**14 条跨源重复推荐**（主缺陷）+ 1 处可接受（GSO 票态恒 UNKNOWN 诚实） |
| READY_FOR_DELIVERY | ⛔ **否（双源合并交付）**：14 重复推荐属阻塞性质量问题；单源各自交付不受此阻 |
| 正式发布前所需 | 见 §8 |

---

## Task 1 — 正式多源运行入口核查

现有多源流程（专用，非平行 Runtime）：

1. **来源注册位置**：无单独"来源注册表"文件。来源以 **可重复 `--input source=evidence_level=<ndjson>`** 传入统一入口即注册（`scripts/run_m4_s3_recommendations.py` 的 run()）。输入 NDJSON = 各来源单源 Runtime 的审计产物（本次用 run_gso/run_xinghai 的真实 run 产物）。
2. **Runtime 调度入口**：`run_m4_s3_recommendations.py`（推荐/读路径）；正式交付用 `scripts/publish_m4_s3_current.py`（薄发布器，**原样复用**同一 run()，零重实现）。
3. **输入文件及 manifest**：每来源一个 NDJSON；run() 生成 `m4_s3_manifest.json`（inputs 列表、counts、status_counts、cross_source_fid_groups、run_id_conflicts、on_sale_subset_count）+ `m4_s3_recommendations.csv`。
4. **M4 消费路径**：run() 内 rebuild（SQLite 三表）→ is_recommendable=VERIFIED∧CLASSICAL → 30 天窗 INCLUDED → on_sale 可购子集。
5. **正式发布指针**：`publish_m4_s3_current.py` 在 rebuild==PASS 且 CSV 存在时，把 `M4_S3_CURRENT/current_run.json` 以 `os.replace` 原子替换；失败保留旧指针与全部历史归档。

→ 本次仅做隔离验证，用 `run_m4_s3_recommendations --output-dir`（非发布器），未动指针。

## Task 2 — 广州双源集成

**隔离双源运行**（`._m7_gz_dual_m4`）：

```
--input GSO=REAL_RUNTIME=gso-….ndjson
--input XINGHAI=REAL_RUNTIME=xinghai-….ndjson
```

- **rebuild: PASS**，`run_id_conflicts: {}`（无身份冲突）
- 各来源独立 source identity/原始证据保留（source_ids={gso},{xinghai}；事件 source_url/program/performers/price 各自原样）
- 复用既有 Event/Observation 构建 + M4 run()，**零 Frozen/identity/dedup 改动**，**无跨源自动合并**（F-id 仅投影折叠，不做合并/不删观察）
- `observations 66 → events_projected 65`（1 条跨源 F-id 折叠）

### 跨来源真实重叠（核心调查）

**广州内部 GSO ↔ 星海：** 两源都在星海音乐厅记录同一批广州交响乐团乐季/新年场次，但**命名不同**（GSO 用 `乐季音乐会 N` 泛名，星海用 `黄屹×蒂博戴…` 艺术家/主题名）。按"同一天+同场地+同时刻(20:00)+同乐团(广州交响乐团/星海音乐厅)"比对，共 **16 场同一场**，以指挥/独奏家交叉验证确认为同一音乐会（非仅场馆相同）：

| 日期 | GSO 名 | 星海名 | 证据 | F-id |
|---|---|---|---|---|
| 2026-12-18 | 乐季音乐会 6 | 黄屹×蒂博戴 法式璀璨浪漫夜 | 黄屹/蒂博戴 | ✗ |
| 2026-12-24 | 乐季音乐会 7 | 余隆的柴科夫斯基协奏曲之夜 | 余隆/左章·周颖 | ✗ |
| 2027-01-01 | 2027（第 35 届）广州新年音乐会 | 2027（第35届）广州新年音乐会 | 同名同刻 | ✓ **合并** |
| 2027-01-10 | 乐季音乐会 8 | 丁嘉滢携手长笛之王帕胡德 | 丁嘉滢/帕胡德 | ✗ |
| 2027-03-06 | 乐季音乐会 9 | 德彪西与拉威尔的梦幻交响 | 西尔万·康布勒兰/沙马尤 | ✗ |
| 2027-03-14 | 乐季音乐会 10 | 黄屹携手卡瓦科斯 | 黄屹/卡瓦科斯 | ✗* |
| 2027-03-27…2027-07-16 | 乐季音乐会 11–19/闭幕 | （艺术家/主题名） | 指挥/独奏一致 | ✗ |

`*` 03-14 星海副本 scope=MIXED（不推荐）→ 仅 GSO 单行，非重复问题。
其余 **14 场**两副本均 CLASSICAL 可推荐 → **精确 F-id 未合并 → 各成一行 → 交叉重复推荐**（见 Task 3）。

**与既有深圳/广州来源：** 加入既有 szso/szbo/szyyt（均深圳）多源复跑 → `cross_source_fid_groups=1`（仍是同一 GSO↔星海新年音乐会组）、`run_id_conflicts={}`、**无深圳↔广州重叠**（F-id 含 city=广州/深圳 结构性不碰撞；且两地无同场）。既有交付无其他广州源（gzdjy 本轮 0 场）。

## Task 3 — 多源 M4 验证

### 观测数 → 投影数 → 推荐数（区分三层次）

| 指标 | GSO | 星海 | 合计/说明 |
|---|---|---|---|
| **来源观察数** observations | 25 | 41 | 66（两源各自单源 run 的 Event 记录，含源内无折叠） |
| **投影事件数** events_projected | — | — | **65**（66 − 1 跨源 F-id 折叠=新年音乐会） |
| **可推荐数** recommendable_rows | 23 | 26 | **49**（is_recommendable = VERIFIED ∧ CLASSICAL） |
| **INCLUDED**（30 天窗） | 2 | 11 | **13** |
| **OUTSIDE_WINDOW** | 21 | 15 | **36** |
| **on_sale 可购子集** | 0 | 11 | **11**（全来自星海 ON_SALE） |

### 票态真实数量
- **ON_SALE = 26**（全部星海，allowBuy=Y 源信号映射，非推断）
- **UNKNOWN = 23**（全部 GSO，源无票态 token，诚实保留）

### 字段保留
- GSO：source_url(season detail)、performers(指挥/独奏)、price 保留；program 刻意不落库（Adapter 已文档化跨源考量，非缺陷）
- 星海：source_url(程序页)、program 41/41、performers/cast、price(min/max) 全部保留

### 身份 / 重复推荐问题（Task 3 重点）
- `run_id_conflicts: {}` → F-id 指纹基础设施正常，无异常身份碰撞
- **但 14 场同一音乐会跨源各推一条 = 14 条重复推荐**（GSO UNKNOWN ×14 + 星海 ON_SALE ×14 双行并出）。根因：F-id 指纹含 `event_name`，两源命名不同 → 不命中；投影/推荐层只按 F-id 折叠，不识别"同场异名"。这是**真实缺陷**（同一演唱会出现两次推荐），列为**阻塞交付项**。

## READY_FOR_DELIVERY 判定

- **单源各自交付：READY**（GSO 23 rec、星海 26 rec 均在真实运行/M4 可消费层面成立；字段、票态各自诚实）。
- **双源合并交付：NOT READY**。14 条跨源重复推荐是阻塞性质量问题，正式发布两源合并前必须先在跨源身份/去重层面获得授权处理（见 §8），否则交付中同一场演唱会重复出现（GSO 无票 + 星海有票各一条），污染推荐质量。

## 正式发布前所需（授权/操作，全在既有边界外）

1. **跨源身份处理授权（前置阻塞）**：是否为 GSO↔星海"同场异名"启用跨源身份归一/去重（候选匹配）。本任务边界明确禁止改 identity/dedup/自动合并 → 未动。需 owner 决策采用何种策略（如：跨源候选匹配把 `(city,date,time,venue,conductor,soloists)` 视为同一场并优选 ON_SALE 副本，或交付前按 GSO 泛名去重保星海可购副本）。一旦授权，参考既有 `M5-S2/S0 跨来源关联验证` 与 `m7-cross-source-matching`（只读旁路设计）。
2. **hall token 归一（可选）**：GSO `交响乐厅/室内乐厅` vs 星海 `交响乐演奏大厅/室内乐演奏厅` 同一物理厅不同 token；虽不阻塞（F-id 用的是 venue=星海音乐厅 非 hall），但若追求一致可并入城市归一授权。
3. **正式发布操作**：owner 授权后，将两源真实 run NDJSON 并入既定多源 `publish_m4_s3_current.py` 流程（含既有其他来源），走原子指针更新；本任务不做。

## 附：真实运行产物（证据）
- GSO real run: `._m7_gso_onb_real`（RUN_ID 83908d47），25 事件，0 失败
- 星海 real run: `._m7_xh_onb_real`（RUN_ID 9d1e97ad），41 事件，0 失败
- 隔离双源 M4: `._m7_gz_dual_m4`（rebuild PASS）
- 双源+深圳 M4: `._m7_gz_sz_m4`（rebuild PASS，cross_source_fid_groups=1）
- 全量测试基线不变（1595 passed / 2 既有无关失败 / 3 skip）
