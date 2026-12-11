# ChordinEvent Crawler — S0 工程结构与数据空间只读盘点

> 状态：只读盘点（S0），未做任何修改、迁移或重构。
> 对象：`<HOME>\Documents\Chordins\chordin_event_crawler\`
> 目标：为后续 `chordins-core` Python Package、运行数据隔离与跨设备恢复提供可执行的工程基线（供 S1 实施方案）。
> 结论标注：**[事实]** = 已确认；**[推断]** = 合理推断；**[未明]** = 尚未查明。

---

## 0. 一句话结论

当前仓库是一个 **无版本控制、单层扁平的"研究报告 + 脚本 + 分散数据"** 综合体：真正的源码包被嵌在 `chordin_event_crawler/chordin_event_crawler/` 的**第二层嵌套目录**；300+ 份报告平铺在仓库根；正式交付历史**分裂在两个项目根**（主根 `M4_S3_RUNS` 只有 12 月 4 个交付，11 月 8 个交付被锁在陈旧副本根 `m4_s5_s1_root_sIVxcE/` 下）。它不是可安装/可迁移的 Modular Monolith，而是**路径约定 + 工作目录依赖**驱动的一套脚本集合。向 `chordins-core` 收敛的主要障碍是 **数据空间离散步、双根分裂、无 git、无 venv/锁文件**。

---

## 1. 仓库真实目录树及职责

物理位置：
- 父目录 `<HOME>\Documents\Chordins\` **[事实]** — 含 `chordin_event_crawler/`、`evidence/`、`ChordinEngine推荐算法(1).pdf`；**非 git 仓库**。
- 仓库根 `<HOME>\Documents\Chordins\chordin_event_crawler\` **[事实]** — 无`.git`、无`.gitignore`。

### 1.1 源码包（真正的可导入代码）

`chordin_event_crawler/chordin_event_crawler/` **[事实]** — 注意：这是**第二层同名嵌套目录**，才是安装源码体。

| 子目录 | 职责 | 证据 |
|---|---|---|
| `pipeline/` | 核心流水线（无状态计算）：audit_log、sqlite_store、classify、dedup、lifecycle、identity、recommendation_filter、cross_source_matching、source_tracker、candidate_*、review_log 等 30 个模块 | `ls pipeline/` |
| `sources/` | 各来源适配器（crawl/fetch/parse）：anticket、beijing_music_hall、cnso、cpo、ncpa、shoac、sso、szbo、szdjy、szso、szyyt、gso、xinghai、gzdjy、wu、kajimoto、verbier、leyou、gd_whly_approval、probes 等 24 文件 | `ls sources/` |
| `models/` | `event.py`（20 字段 Event / V1.1 frozen）、`raw_candidate.py` | `ls models/` |
| `fixtures/` | 每个来源的离线样本（offline 测试用），含 `cross_source_gz`、`synthetic_cases.py` | `ls fixtures/`（30 项） |
| `tests/` | 104 个 `test_*.py` | `ls tests/*.py \| wc -l` |
| 顶层文件 | `pyproject.toml`、`requirements.txt`、`README.md`、`SOURCE_TRUST_MATRIX.md`、`V1.4-B1_SOURCE_TECH_RECON.md` | `ls` |

### 1.2 运行入口（脚本）

`chordin_event_crawler/scripts/` **[事实]** — 约 60 个 `.py`，分三类：

- **单源 Runtime 采集** `run_*.py`：run_anticket / run_beijing_music_hall / run_cnso / run_cpo / run_gso / run_gzdjy / run_kajimoto / run_leyou_shanghai / run_ncpa_offline / run_ncpa_real / run_shanghai_music_hall / run_shoac / run_sso_offline / run_szbo / run_szdjy / run_szso / run_szyyt / run_verbier_festival / run_wu_promotion / run_xinghai / run_gd_whly_approval
- **M4 发布/读取/渲染**：`publish_m4_s3_current.py`（写指针）、`read_m4_s3_current.py`（只读消费者）、`render_m4_s3_current.py`（M4_S5_S2 展示）、`run_m4_s3_recommendations.py`（重建+过滤核心）
- **管理与一次性驱动**：`rebuild_sqlite.py`、`quality_report.py`、`build_cross_source_matches.py`、`hint_m4_s3_current.py`、`fold_m4_s3_cross_source_display.py`、`record_decision.py`、`decision_report.py`、`run_source_tracker.py`、各 `*_smoke.py`

### 1.3 根级一次性驱动

`chordin_event_crawler/` 根下 6 个散文件 **[事实]**：`m6_ncpa_publish_driver.py`、`m6_ncpa_source_url_fix_driver.py`、`m7_bj_status_transition_driver.py`、`m7_bmh_redelivery_driver.py`、`verify_status_diff.py`、`verify_status_projection.py`。这些是"一次性数据修复驱动"，与 scripts/ 分离放置，属于历史遗留的非常规入口位置。

### 1.4 报告（文档）

- **307 份 `*.md` 平铺在仓库根**（M4/M6/M7/BJ_SH/PHASE2/RUNTIME 等全部报告）**[事实]**：`ls *.md | wc -l` = 307
- **不存在 `docs/` 目录** **[事实]**：`ls docs` → No such file or directory
- README 自身声明"V1-era 文档已过时" **[事实]**（`chordin_event_crawler/README.md` "Status note — this file is the V1-era README and is now substantially out of date"）

### 1.5 数据/任务工作目录（79 个隐藏目录）

`.*_run_*` / `.m6_*` / `.m7_*` / `.*_*_evidence` 等 **[事实]**：`ls -d .*/ | wc -l` = 79。每个都是某次 task 的独立工作区，存放该次运行的原始 NDJSON + SQLite + HTML 快照。**这是历史上最重要的"证据"空间，但与主链路无统一约定。**

---

## 2. 真实数据空间地图

### 2.1 数据载体（权威性排序）

| 载体 | 路径形态 | 权威级 | 读写方 | 可重建性 |
|---|---|---|---|---|
| **NDJSON audit 记录** | `M4_S3_RUNS/<delivery>/inputs/*.ndjson`、`.*_run_*/*.ndjson`、各 task 目录 | **唯一权威事件证据**（`sqlite_store.py` docstring："The NDJSON remains the single authoritative audit evidence; the SQLite file is a recomputable query projection"）[事实] | run_*.py 写；publish/read/render 读 | 不可重建（须源端采集）|
| **SQLite 投影** | `.*_run_*/*.sqlite` / `*.db`（53 个）| 可重算投影 | `sqlite_store.rebuild(audit_dir, out_db)` 生成；读 | **可重建**（D-2）|
| **M4 正式交付** | `M4_S3_RUNS/<delivery_id>/`（`m4_s3_recommendations.csv` + `m4_s3_manifest.json` + `inputs/`）| 生产可见数据 | publish 写；read/render 读 | 含 inputs 快照，可部分重建 |
| **当前指针** | `M4_S3_CURRENT/current_run.json` | 生产"当前"锚点 | publish 写（原子 replace）；read 读 | 指向性文件 |

### 2.2 主链路地址（当前指针指向）

`M4_S3_CURRENT/current_run.json` **[事实]**：
```json
{
  "delivery_id": "20261205-000236-656409",
  "csv_path": "M4_S3_RUNS/20261205-000236-656409/m4_s3_recommendations.csv",
  "manifest_path": "M4_S3_RUNS/20261205-000236-656409/m4_s3_manifest.json",
  "inputs_dir": "M4_S3_RUNS/20261205-000236-656409/inputs"
}
```
路径为**相对路径**，仅相对"发布它时的项目根"有效。manifest 记录 `counts`：observations=647 / events_projected=582 / recommendable=107 / INCLUDED=57 / OUTSIDE_WINDOW=50 / on_sale=17 / cross_source_fid_groups=7，`rebuild=PASS`。

### 2.3 ⚠️ 双根分裂（最重要发现）

存在**两个项目根，各自持有独立 `M4_S3_CURRENT/current_run.json` 和 `M4_S3_RUNS/`** **[事实]**：

| 根 | 路径 | 交付涵盖 | current 指向 |
|---|---|---|---|
| 主根 | `chordin_event_crawler/` | `M4_S3_RUNS/` 仅 **4** 个（20261201、1204×2、1205）| 20261205-000236-656409 |
| 陈旧副本根 | `chordin_event_crawler/m4_s5_s1_root_sIVxcE/` | 其下 `M4_S3_RUNS/` 有 **8** 个（20261117、1122×2、1123×2、1124、1127×2）| 20261127-231338-240598 |

→ 全仓库共 38 个 `m4_s3_recommendations.csv`（`find` 计数），但**正式"历史交付链"被切成两段**：12 月段在主根、11 月段在陈旧副本根。任何依赖"历史全部保留且可寻址"的迁移，必须先厘清这段分裂。**[事实]**

### 2.4 展示/验证空间

- 展示：`M4_S5_S2_rendered/<delivery_id>/recommendations.md`（只读渲染，最新为 20261122，**落后于当前交付**）[事实]
- 验证：`M4_S2_validation_output/`、`M4_S3_validation_output/`（m4_s2/m4_s3 csv+manifest）[事实]
- 生命追踪 state：`run_source_tracker.py --config <json>` + 调用方指定的 SQLite 路径（`._m7_source_tracker_demo/`）[事实]

### 2.5 各类数据总量

`du -sh` = **67MB**；`.md`=325、`.py`=252、`.ndjson`=199、`.sqlite/.db`=53、`.csv`=48、`.json`=188，隐藏工作目录 79 个 **[事实]**。

---

## 3. Python 依赖与运行入口关系

### 3.1 依赖

`chordin_event_crawler/pyproject.toml` **[事实]**：
- 包名 `chordin-event-crawler` v0.1.0，`requires-python >=3.10`
- **运行时依赖仅 `requests>=2.31`**；dev 仅 `pytest>=8.0`
- `requirements.txt` 注明：经全 70 `.py` AST 扫描，第三方依赖只有 `requests` + `pytest`

### 3.2 安装方式与环境

- **无可编辑安装证据**：包靠 `sys.path.insert` 解决导入，不依赖 `pip install`（各脚本头部 `_CODE_ROOT = Path(__file__).resolve().parents[1] / "chordin_event_crawler"` 后 `sys.path.insert`）[事实]
- **无 venv、无锁文件**：`find ... -name pyvenv.cfg` → 空 [事实]；系统 Python **3.14.6** [事实]
- 测试跑法：`python -m pytest`（pytest `testpaths=["tests"]`，基于 rootdir 取本地包）；`.pytest_cache` 存在于父目录与嵌套包两处 [事实]

### 3.3 运行链

```
run_*.py (source crawl → audit NDJSON → .sqlite)      # 每源独立入口，--audit-dir/--out 由调用方给
  → run_m4_s3_recommendations.run(inputs, archive_dir, today)   # 重建+过滤（幂等，无状态）
  → publish_m4_s3_current.py                                      # 生成 delivery + 原子写指针
  → read_m4_s3_current.py / render_m4_s3_current.py               # 只读消费者/展示
```

---

## 4. 路径耦合与跨设备迁移障碍

> 本节代码级证据由我直接核验 + 子代理独立扫描（file:line 见各条）。

### 4.1 已确认的路径约定

**两套"代码根"解析（均 CWD 无关）：** 经全代码扫描，只有两种惯用法 **[事实]**：
- `ROOT = Path(__file__).resolve().parents[1]`：M4 体系脚本（`publish_m4_s3_current.py:45`、`read_m4_s3_current.py:36`、`render_m4_s3_current.py:48`、`hint_m4_s3_current.py:54`、`build_cross_source_matches.py:34`、`fold_m4_s3_cross_source_display.py:60`、`run_m4_s3_recommendations.py:29`、`prepare_shoac_publish.py:65-67`、`run_source_tracker.py:34` 等）。
- `_CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "chordin_event_crawler"))`：所有 `run_*.py` 适配器 + smoke 脚本，仅用于 `sys.path.insert` + fixtures 默认（run_anticket:101、run_szso:65、run_szyyt:48 … 全 ~20 个）。

依赖"脚本必须位于 `<root>/scripts/`"这一约定；拷贝单个脚本运行即失效。

**1. 内核包（`pipeline/`/`sources/`/`models/`）零模块级路径常量** **[事实]**：所有文件系统路径一律以函数/CLI 参数进入（`sqlite_store.rebuild(audit_dir, out_db)`、`audit_log.start(..., directory)`、`source_tracker.TrackerStore(path)`、`review_log` 全部 args）。**调用方传相对路径时相对 CWD 解析** → 运行数据空间不锚定代码，而锚定"操作者从哪里调用"。
2. **指针内路径为相对路径**：`current_run.json` 的 `csv_path/manifest_path/inputs_dir` 是 `M4_S3_RUNS/<id>/...` 相对值，只相对"发布时的根"解析 **[事实]**。
3. **read 有路径逃逸防护**：`read_m4_s3_current.py:151` 校验指针相对路径不得含 `..`/绝对/跨 delivery 逃逸 **[事实]**。
4. **run_*.py 输出路径完全由调用方提供**：`--audit-dir`、`--out` 均为 required，仓库无"统一 observations 目录"约定 → NDJSON/SQLite 落在调用者指定位置（实践上散落于 79 个 task 目录）[事实]。
5. **manifest 记录的是"原始输入源路径"**（指向 `.m7_bj_status_transition_run_final\...ndjson` 等 task 目录，带反斜杠）；delivery 的 `inputs/` 是**拷贝快照**，原始证据仍在各处 [事实]。

### 4.3 子代理交叉验证的额外耦合点（file:line 证据）

- **环境变量：全仓库仅 1 处 `os.environ`，在测试里** `tests/test_v17_candidate_export_cli.py:513`。**无任何 `os.getenv`/`expanduser`/`%USERPROFILE%` 依赖** → 路径不含环境变量耦合 [事实]。
- **绝对用户路径硬编码：仅 1 处** `tests/test_h1v1_program_cleanup_verification.py:125` `_RUNDIR = Path("<HOME>/Documents/Chordins/...")`（测试 fixture），代码/脚本无其他 `C:\Users` [事实]。
- **硬编码输出默认目录**：`run_m4_s3_recommendations.py:172 --output-dir=ROOT/"M4_S3_validation_output"`、`run_m4_s2_read_path.py:102 --output-dir=ROOT/"M4_S2_validation_output"`、`render_m4_s3_current.py:53 --out=ROOT/"M4_S5_S2_rendered"/<id>/recommendations.md`（含拒绝写入 archive 的护栏 568-577）[事实]。
- **`run_source_tracker.py:91` 默认 `--store = ".source_tracker.sqlite"`** —— 这是**唯一 CWD 相关的可写默认**（相对 CWD）[事实]。
- **`prepare_shoac_publish.py` 硬编码旧 task 目录**：`ROOT/".m7_shoac_real_run_20261126_1346"/audit/SHOAC-d1aefda7...ndjson`（77-79）、`ROOT/"m4_s5_s1_root_sIVxcE"` + `"M4_S3_RUNS"/"20261124-113544-948074"`（83-85、280）——**证明 `m4_s5_s1_root_sIVxcE` 仍被脚本读取** [事实，解除 §10 未明项]。
- **`leyou_shanghai_fetch.py:32-34,62` 默认 `--outdir` 写进 `fixtures/leyou_shanghai/`**：一个网络采集脚本把 `page_N.json`+`MANIFEST.json` 写进**只读测试数据空间**。**跨空间污染隐患** [事实]。
- **输入回退硬编码历史目录**：`run_m4_s3_recommendations.py:181-184`/`run_m4_s2_read_path.py:107` 无 `--input` 时回退 `.phase2_s3_run_20261106T193911`、`.phase2_s6_run_20261107T192809` [事实]。

### 4.2 迁移障碍清单

| 障碍 | 类型 | 影响 |
|---|---|---|
| 无 git / 无.gitignore | 变更控制 | 无版本回滚、无跟踪范围概念；子代理确认无 `.git`；备份靠手工复制文件（`sources/szyyt.py.h1c1_backup_pre_fix` 等 3 个历史备份文件在源码目录）[事实] |
| 无 venv/锁文件 | 环境重建 | 跨设备恢复到另一台机须重新装 requests/pytest，且版本未钉死 |
| 双根分裂 | 数据一致性 | 主根指针只认 4 个 12 月交付；11 月历史在 `m4_s5_s1_root_sIVxcE`，其 current 仍指向 11-27。迁移前必须归一 |
| 数据空间离散步 | 可迁移性 | 197 NDJSON / 53 SQLite / 79 个 task 目录无统一根，"源码/运行数据/生产数据"三空间未分离 |
| 第二层嵌套包 + 根级驱动混放 | 结构 | 真正的包被藏在 `chordin_event_crawler/chordin_event_crawler/`，根级散落一次性驱动 6 个 `.py`、6 个 `._*.txt` 检查点、4 个 `._proto_*.json` |
| manifest 绝对/相对输入路径指向 task 目录 | 可移植 | 拷贝 delivery 时不保证 inputs 的"原始"路径在新机存在 |
| 大量历史证据 `.html` 快照在 task 目录 | 体量 | 67MB 中相当部分是不可再采的页面快照；迁移须决定是否保留 |

---

## 5. 目标 `chordins-core` Package 架构差距分析

对照任务"长期目标"逐项差距：

| 目标 | 现状 | 差距 |
|---|---|---|
| 统一可安装 `chordins-core` Package | 包名 `chordin-event-crawler` v0.1.0，靠 sys.path 注入 | 无真实安装产物/打包元数据完整语义；需决定新包名与入口 |
| 按领域模块组织（Sources/Discovery/Lifecycle/Events/Matching/Recommendation/Delivery/Quality）| `sources/`、`pipeline/`（其中已含 lifecycle、identity、dedup、recommendation_filter、cross_source_matching、candidate_*、quality、source_tracker）| **内核已按此粒度散落**，但无包边界封装；Discovery 散布在各 adapter 内 |
| Runtime/管理脚本/API/App 作为外围入口 | `scripts/` 是唯一入口层（run_*/publish/read/render/管理）| 无 API/App；入口层与内核未分离（根级还有 6 个一次性驱动混入）|
| 源码/运行数据/生产数据三空间独立 | 三者全混在同一仓库根，数据还跨双根 | 未分离，最大差距 |
| 跨设备迁移与环境重建 | 无 git、无 venv、无锁文件、数据相对路径、双根 | 未达迁移就绪 |
| 不提前拆多包/微服务 | 单仓库一个包 | 相符 |

**结论**：向 `chordins-core` 收敛的第一步不是重写业务逻辑，而是**把"内核计算（pipeline/sources/models）+ 入口脚本 + 数据空间 + 文档"四者解耦**，并先把数据空间（尤其双根）归一到一个明确的运行数据根下。

---

## 6. 低风险优先整理项

这些不改业务逻辑、风险最低，建议 S1 先做（**均为"新增"层，不触碰既有文件**）：

1. **建立 git 仓库 + `.gitignore`**：先纳入源码（`chordin_event_crawler/chordin_event_crawler/` + `scripts/` + 根级报告），把 `M4_S3_RUNS`、`M4_S5_S2_rendered`、79 个 task 目录、`__pycache__` 加入忽略。仅新增，不删。
2. **双根归一（只读梳理→再决定）**：先产出一张"全仓库交付/证据清单"，确认 `m4_s5_s1_root_sIVxcE` 是否可视为已废弃副本（其 current 停在 11-27）。**是否移动属高风险，须单独授权**。
3. **钉死依赖**：新增 `requirements.lock` / `pyproject` dev 组明确版本（不卸载现有环境）。
4. **统一运行数据根**（新增目录，如 `runtime_data/`）作为后续 run/publish 的输出目的地约定——但注意"不创建目标目录"禁令，此作为 S1 建议而非本期动作。
5. **文档整理**：307 份根级 `.md` 可按阶段（V1/PHASE2/M4/M5/M6/M7/方向）归入 `docs/`（本期为只读，此项列建议）。

> ⚠️ 上述均为**建议**，本条 s1 只读任务**未执行任何一项**。

---

## 7. 需要保持兼容的旧结构

迁移到 `chordins-core` 时**不得破坏**以下既有约束（源自 memory + 代码）：

- **M4_S3_CURRENT / M4_S3_RUNS 的读路径契约**：`read_m4_s3_current.py` 消费 `current_run.json` + CSV 19 列 + manifest（19 列清单在 read 脚本 REQUIRED_COLUMNS），展示层依赖 `latest_obs_id`（`<run_id>:<seq>`）匹配 archive NDJSON。**[事实]**
- **NDJSON 权威性 + SQLite 可重算投影**两级模型，重建 `sqlite_store.rebuild`。**[事实]**
- **`event_json` 20 字段 V1.1 frozen 常量**（models/event.py + 各 report）。
- **审计 `run_header`/`event`/`run_meta` 记录类型 + `snapshot_hash` 规则**（`pipeline/audit_log.py`）。
- **来源适配器 crawl/fetch 接缝**与 `--offline` 注入 fixtures 的测试模式。
- **SOURCE_TRUST_MATRIX.md** 作为来源信任/出处登记，是恢复各来源接入能力的配置依据。
- **历史交付与证据目录不得被迁移脚本擅自删除/改写**（本次只读亦遵守）。
- ⚠️ **`m4_s5_s1_root_sIVxcE` 并非纯死副本**：`prepare_shoac_publish.py:83-85,280` 硬编码读取其中的 `M4_S3_RUNS/20261124-113544-948074`。因此**双根在归一前不得视为可整体清除**——必须先解除该脚本对副本根交付的引用，才能安全迁移 11 月段。**[事实]**

---

## 8. 高风险区域及明确禁止擅自迁移的内容

### 8.1 高风险（须单独授权才能动）

| 项 | 风险 |
|---|---|
| **`M4_S3_CURRENT/current_run.json` 及主根 `M4_S3_RUNS/`** | 生产"当前"锚点；指针被 publish 原子维护。任何移动会破坏 read/render 现有解析。**禁止本期修改** |
| **`m4_s5_s1_root_sIVxcE/` 陈旧副本根** | 是否废弃/迁移未定；其 8 个 11 月交付是唯一历史，误删即丢。**只读，不删不搬** |
| **NDJSON 事件证据（199 个）** | 唯一不可重建权威数据，散落各处。重建/迁移前必须完整盘点 ID 与 dedup 语义。 |
| **Frozen Core**（models/event.py 20 字段、V1.1 schema、各 frozen 常量）| 被大量测试与报告作为基准；改动波及全链。禁止擅改。 |
| **各 task 目录内的 `.html` 页面快照** | 源端可能已变化，属不可再采证据；是否随迁移保留需决策，不能自行丢弃。 |

### 8.2 明确禁止（任务红线，本期亦未做）

- 不修改任何既有代码/配置/目录；不创建 Package 或目标目录。
- 不移动/删除/重命名文件；不重建数据库；不跑正式采集/发布。
- 不改 `current_run.json` 与任何正式交付；不改 Frozen Core；不做会引入副作用的大规模测试。
- 不编辑 Notion。

---

## 9. 关键证据索引（file:line / 文件）

- 双根分裂：`M4_S3_RUNS/`（4 交付）+ `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/`（8 交付）；主指针 `M4_S3_CURRENT/current_run.json`→20261205；副本指针 `m4_s5_s1_root_sIVxcE/M4_S3_CURRENT/current_run.json`→20261127-231338。
- NDJSON 权威、SQLite 可重算：`chordin_event_crawler/pipeline/sqlite_store.py` docstring（"The NDJSON remains the single authoritative audit evidence; the SQLite file is a recomputable query projection (D-2)"）。
- 相对路径根解析：`scripts/publish_m4_s3_current.py`、`scripts/read_m4_s3_current.py`、`scripts/render_m4_s3_current.py` 的 `ROOT = Path(__file__).resolve().parents[1]`。
- 指针相对路径 + read 逃逸防护：`M4_S3_CURRENT/current_run.json`；`scripts/read_m4_s3_current.py`（REQUIRED_COLUMNS 19 列、路径校验）。
- run 输出由调用方给：`scripts/run_szso.py` 的 `--audit-dir`、`--out` required；其余 run_*.py 同构。
- manifest 原始输入路径指向 task 目录：`M4_S3_RUNS/20261205-000236-656409/m4_s3_manifest.json`（`._m7_bj_status_transition_run_final\...`）。
- 依赖：`chordin_event_crawler/pyproject.toml`（requests + pytest，>=3.10）；`requirements.txt`（AST 扫描注）。
- 环境：`python --version` → 3.14.6；无 `pyvenv.cfg`；无 `.git`/`.gitignore`。
- 手工备份代替 git：`sources/szyyt.py.h1c1_backup_pre_fix`、`.s5_backup_pre_fix`、`.szyyt_a2p_backup_pre_fix`。
- 遗留常量：`pipeline/audit_log.py:30 SOURCE = "szdjy"`（模块泛化后残留，**非缺陷但证 string/复制痕迹**，[推断]）。
- README 声明过时：`chordin_event_crawler/README.md` "Status note — ... now substantially out of date"。
- 内核包零路径常量 + 全参数注入：`sqlite_store.py:303`、`audit_log.py:203-210`、`source_tracker.py:196-200`、`review_log.py:152-347`。
- 唯一 os.environ：`tests/test_v17_candidate_export_cli.py:513`；唯一绝对用户路径：`tests/test_h1v1_program_cleanup_verification.py:125`。
- 硬编码输出默认目录：`run_m4_s3_recommendations.py:172`、`run_m4_s2_read_path.py:102`、`render_m4_s3_current.py:53`。
- CWD 相对可写默认：`run_source_tracker.py:91 --store .source_tracker.sqlite`。
- `prepare_shoac_publish.py:77-85,280`（读 `.m7_shoac_real_run_20261126_1346` 与 `m4_s5_s1_root_sIVxcE/.../20261124-113544-948074`）；`leyou_shanghai_fetch.py:32-34,62`（写 fixtures）。

---

## 10. 已确认 vs 推断 vs 未明

**已确认**：无 git/无 .gitignore；无 docs/（报告平铺根，307 份）；双根分裂（交付历史切两段）；源码在第二层嵌套包 `chordin_event_crawler/chordin_event_crawler/`；运行时依赖仅 requests+pytest；系统 Python 3.14.6、无 venv/锁文件；NDJSON 权威+SQLite 可重算；`Path(__file__).resolve().parents[1]` + `_CODE_ROOT` 两套根解析（均 CWD 无关）；内核包零模块级路径常量（全参数注入，相对路径按 CWD 解析）；指针相对路径 + read 逃逸防护；run_*.py 输出路径调用方提供；唯一 `os.environ` 在测试；唯一绝对用户路径在测试；`run_source_tracker --store .source_tracker.sqlite` 为唯一 CWD 相对可写默认；`leyou_shanghai_fetch` 把运行产物写进 `fixtures/`（跨空间污染）；`prepare_shoac_publish` 读取 `m4_s5_s1_root_sIVxcE`。

**合理推断**：`m4_s5_s1_root_sIVxcE` 是早期"真实发布演练"的快照根（目录名 `root_sIVxcE` 类似随机根，其 current 停在 11-27）；`pipeline/audit_log.py:30 SOURCE="szdjy"` 为复制残留；`_proto_*.json`/`._*.txt` 为一次性调试产物。

**尚未查明**：
- `M4_S5_S2_rendered` 是否需与当前交付同步（最新渲染 20261122 < 当前 20261205）。
- 全部 199 个 NDJSON 中哪些是"正式交付 inputs 快照"、哪些是"task 中途证据"，尚无权威索引。
- probe config 仅 `.example`，真实调度配置是否由调用方在外部创建（未在仓库内）。
- 第三方依赖树是否严格等于声明的 requests+pytest（requirements.txt 的 AST 扫描断言未独立装包复验）。

---

*本报告为 S0 只读盘点的可交付基线。所有动作均为只读；未构建任何目标结构。*
