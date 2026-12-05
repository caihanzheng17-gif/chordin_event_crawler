# S1-A3：首次 Git 提交清单与安全检查

- 任务：建立 Chordins 首次 Git 提交的**精确白名单**（列出源码包、Tests/Fixtures、scripts/drivers、配置模板、A+B 73 文档、选定 C 里程碑、旧根活动源码、`.gitignore`），执行安全检查，给出 S0/S1 绝对路径修订建议。
- 方法：只读检查，复用 S1-A2 已落地的 `.gitignore` 与临时验证仓库的 `git check-ignore` 结果（对真实仓库 1706 文件的纳入/排除集合）。本阶段**不执行 git init/add/commit、不修改任何既有文件、不修改 `.gitignore`**。
- 边界遵守：仅新增本报告；未触碰正式交付/current_run/Frozen Core/Notion；未移动/删除/清理数据。

---

## 0. 重要修正声明（相对 S1-A1/A2 的报告数字）

**S1-A1/A2 中"S0 1 处路径 / S1 3 处路径"为低估**（当时展示层仅截取前 3 行样本）。本次全量核对真实数字为：

| 报告 | 绝对路径出现次数 | 所在行 |
|------|-----:|------|
| `S0_ENGINEERING_STRUCTURE_AND_DATA_SPACE_INVENTORY.md` | **4** | L4、L19、L20、L153 |
| `S1_ENGINEERING_ASSET_AND_AGENT_ENVIRONMENT_INVENTORY.md` | **18**（17 行，L145 含 2 处） | L4、L63、L71、L101、L139、L145、L157、L168、L173、L208、L235、L247、L291、L301、L302、L303、L351 |
| **合计** | **22** | — |

两文件均为 A 类（含个人环境描述），全部属 **PATH_REFERENCE_ONLY**（对既有代码/Agent 环境的述评路径，非工程正文固化）。修订建议见 §IV。

---

## 一、最终首次提交白名单（精确到文件/明确目录）

白名单 = **源码+配置 443** + **A+B 文档 73** + **推荐 C 里程碑 20** + **`.gitignore`（已含于 443）** = **536 个文件**。

### 1. 源码包 / Tests / Fixtures / 配置（443，含 `.gitignore`）

| 区域 | 文件数 | 内容 |
|------|-----:|------|
| `chordin_event_crawler/sources/` | 24 | 全部 Adapter（`szyyt.py`、`szso.py`、`anticket.py`、`ncpa.py`、`shoac.py`、`probes.py` 等 + `__init__.py`）；**排除** `szyyt.py.*_backup_pre_fix` 非活动备份 |
| `chordin_event_crawler/pipeline/` | 30 | 29 `.py` + `ALIAS_MAINTENANCE.md`（`recommend.py`、`cross_source_matching.py`、`source_tracker.py`、`dedup.py`、`classify.py`、`sqlite_store.py` 等） |
| `chordin_event_crawler/models/` | 3 | `event.py`、`raw_candidate.py`、`__init__.py` |
| `chordin_event_crawler/tests/` | 104 | 全部 pytest 测试文件 + `__init__.py` |
| `chordin_event_crawler/fixtures/` | 205 | 离线测试数据（99 html + 93 json + 其它），全部保留；仅排除其 `__pycache__/*.pyc` |
| `chordin_event_crawler/` 根级（非子目录） | 6 | `pyproject.toml`、`requirements.txt`、`README.md`、`SOURCE_TRUST_MATRIX.md`、`V1.4-B1_SOURCE_TECH_RECON.md`、`V12_SOURCE_TRUST_AUDIT_REPORT.md` |
| `scripts/` | 63 | 全部运行/工具/mainline 脚本 + `source_probe_config.example.json`（安全模板） |
| 根 `*.py` drivers | 6 | `m6_ncpa_publish_driver.py`、`m6_ncpa_source_url_fix_driver.py`、`m7_bj_status_transition_driver.py`、`m7_bmh_redelivery_driver.py`、`verify_status_diff.py`、`verify_status_projection.py` |
| 旧根活动源码 | 1 | `m4_s5_s1_root_sIVxcE/publish_driver.py`（仍被引用，精确保留；其数据目录已排除） |
| `.gitignore`（根） | 1 | S1-A2 已创建 |

**小计：443**（24+30+3+104+205+6+63+6+1+1）。

### 2. A+B 长期/核心文档（73）

即 S1-A1 的 A=34 + B=39 全部 73 份（`.md`，若包含 S0/S1/S1_A1* 即已计入 A）。逐份列表见 S1_A1_ROOT_MARKDOWN_CLASSIFICATION.md §3.1–3.2。

### 3. 推荐 C 类里程碑文档（20）

任务述及"ChatGPT 已选定的 C 类"，但会话中**无已确定的选择清单**，故本清单给出**推荐里程碑子集 20 份**（平台收尾/正式交付/主链接入高价值报告），**列为待人工确认项**：

```
M4_S4_FINAL_CLOSEOUT_REPORT.md
M4_S5_S2_IMPLEMENTATION_REPORT.md
M5_S2_S3_IMPLEMENTATION_AND_STAGE_CLOSEOUT.md
M6_LEYOU_ANTICKET_FORMAL_DELIVERY_REPORT.md
M6_SOURCE_QUALITY_IMPROVEMENT_PRIORITY.md
M7_ALL_SOURCE_LIFECYCLE_APPLICABILITY_AUDIT.md
M7_BEIJING_CLASSICAL_CANDIDATE_FORMAL_STATUS_TRANSITION.md
M7_BEIJING_PHASE1_FORMAL_DELIVERY.md
M7_BMH_FORMAL_INCREMENTAL_REDELIVERY.md
M7_GUANGZHOU_CROSS_SOURCE_DISPLAY_VERSION_GATE_IMPLEMENTATION.md
M7_GUANGZHOU_M4_CROSS_SOURCE_DISPLAY_DEDUP_IMPLEMENTATION.md
M7_GUANGZHOU_NATIONAL_AND_OFFICIAL_SOURCE_INTEGRATION.md
M7_SHANGHAI_SOURCE_PHASE_CLOSEOUT.md
M7_SHENZHEN_SOURCES_RUNTIME_CLOSEOUT.md
M7_SOURCE_LIFECYCLE_TRACKER.md
M7_SOURCE_MAINLINE_INTEGRATION_SUMMARY_REPORT.md
M7_SZYYT_TASK_G_FORMAL_INCREMENTAL_DELIVERY.md
NEXT_REGIONS_DOMESTIC_CITY_RESERVE_MAP.md
SOURCE_PORTFOLIO_AND_DEFER_AUDIT.md
GLOBAL_ENGINEERING_STATUS_AUDIT.md
```

> C 类全部 80 份的完整池见 S1_A1_ROOT_MARKDOWN_CLASSIFICATION.md §3.3。若 ChatGPT 另有选定集合，可替换本 20 份（计入总数随之变化，正文其余不变）。

### 4. 首次提交预计文件数

**536 个文件**（443 源码/配置 + 73 A+B + 20 推荐 C）。若 C 调整，总数 = 516 + C 数量。

---

## 二、明确排除清单及原因

| 排除项 | 原因 |
|------|------|
| `M4_S3_RUNS/`、`M4_S3_CURRENT/`、`M4_S2_validation_output/`、`M4_S3_validation_output/`、`M4_S5_S2_rendered/` | 正式交付 + current_run 指针 + 验证/渲染输出（`.gitignore` §3 排除） |
| 历史 NDJSON / SQLite / 运行证据 / 临时输出（`. m*_run*`、`._m7_*`、`.phase2_*`、`.smh_*`、`.beijing_*`、`.recon_*`、`_m7_*`、`_recon_tmp`、`_mct_recon`、`_shcm_recon`、`_wu_case_e_evidence`、`recon`、`chordin_recon`、`beijing_recon`、`bjrecon`、`bj_rec` 等） | 历史侦察/运行/证据（`.gitignore` §4 排除） |
| 旧根数据 `m4_s5_s1_root_sIVxcE/{M4_S3_RUNS,M4_S3_CURRENT,M5_S2_*,consume_*}` | 旧交付/输出；仅保留 `publish_driver.py`（§5 排除） |
| **D/E/REVIEW 类 Markdown（157 份）** | A1 分类为历史运行报告/已取代/待审；根 `.md` 不 gitignore，但**首提交用白名单 `git add` 明确不纳入** |
| **`DQ_B0_COMPARISON_DETAIL.csv`（根，5.8KB）** | 单次数据比对产物，非源码非 fixture；A2 按"不确定先保留"未忽略，A3 **白名单明确排除** |
| 一次性侦察脚本/临时目录（`.recon_tmp/*.py`、`_mct_recon/*.py`、`_recon_tmp/_verify_wu.py` 等） | 非准则源码，随证据目录排除 |
| 缓存（`__pycache__`、`*.pyc`、`.pytest_cache`）、日志 | 可重建 |
| SQLite/DB 投影（`*.sqlite`、`*.db`） | 可重建投影 |
| Agent 凭据/个人配置/会话（`.claude/`、`.codex/`、`.env`、`auth.json`、`*.key`、`*.pem` 等） | 个人环境，防御性忽略 |

---

## 三、安全检查结果

### 1. 代码/配置文件凭据扫描
对白名单内全部 **231 个 `.py`/`.json`/`.toml`/`.cfg`/`.ini`/`.txt`**（不含 `.example.json`、不含 fixtures）执行模式扫描（api_key / token / password / secret / Authorization / Bearer / private key / cookie）：
- **命中：0**。无真实 API Key、Token、密码、Cookie、私钥或个人凭据。

### 2. 配置模板
- `scripts/source_probe_config.example.json`：`.example.json` **安全模板**（无真实值），正确纳入。
- `pyproject.toml` / `requirements.txt`：纯构建/依赖声明，无凭据。
- 无真实凭据配置文件进入白名单。

### 3. Fixtures 凭据扫描
对全部 fixtures（.json/.html/.txt/.js/.raw，离线采集数据）扫描 set-cookie / api_key / bearer / "password" 模式：
- **命中：0**。离线采集样本不含真实会话/凭据。

### 4. `.gitignore` 无误排源码（复核）
- 被忽略的 `.py` 共 25 个，**全部**位于点号证据/运行目录或为 `__pycache__` 字节码，无一为准则源码。
- Fixtures 中被忽略项仅 `__pycache__/*.pyc`；99 html + 93 json 全在纳入集合。
- 复核通过：sources=24、pipeline=30、models=3、tests=104、scripts=63、根 drivers=6、旧根 driver=1 均在纳入集合。

### 5. 遗漏源码/配置/文档检查
全树 255 个 `.py/.toml/.cfg/.ini/.example.json/requirements/.gitignore` 枚举：**可见源码/config 全部进入白名单**；树中其余 `.py` 均为证据目录一次性侦察脚本（正确排除）。无遗漏。

### 6. CSV 与 D/E/REVIEW 不进首提交
- `DQ_B0_COMPARISON_DETAIL.csv`：白名单不含（A3 白名单排除）。
- D/E/REVIEW 157 份：白名单不含（A+B 73 与 20 C 之外一律不 add）。

---

## 四、S0/S1 绝对路径修订建议（不修改原文，供 A4 前落地）

22 处 `<HOME>...` 均为 **PATH_REFERENCE_ONLY**。最小改写方案（不改语义）：

| 类型 | 示例行 | 建议改写 |
|------|--------|---------|
| **盘点范围/对象描述** | S0 L4/L19/L20；S1 L4 | 改为相对仓库路径：`<repo-root>/chordin_event_crawler/`、`<repo>/chordin_event_crawler/`、`<repo>/chordin_event_crawler/`；父目录 `<HOME>\Documents\Chordins\` → `<parent-of-repo> Chordins/`（不输出用户名） |
| **描述代码中的硬编码路径** | S0 L153；S1 L63/L71 | 保留描述，仅将路径替换为占位：`_RUNDIR = Path("<repo-root>/tests/.../.phase2_s6_run_<date>")`，注明"占位以去标识" |
| **Agent 环境位置（仓库外）** | S1 L101/L139/L145/L157/L168/L173/L208/L235/L247/L291/L301/L302/L303/L351 | 这些路径指向 `.codex`/`.claude`/CCR/Profile 等**用户级环境**，非仓库内容。最小处理：将 `<HOME>\` 统一替换为 `<HOME>/`（去用户名）或 `<user-profile>/`；`<PROGRAMFILES>\WindowsApps\OpenAI.Codex_<ver>` → `<PROGRAMFILES>\WindowsApps\OpenAI.Codex_<ver>` |

> 统一最小改法：先把 22 处 `<HOME>\` 全部替换为 `<HOME>\`、`<HOME>`（无尾斜杠者替换为 `<HOME>`）、`<HOME>` → `<HOME>/`；再把 `<PROGRAMFILES>\WindowsApps\OpenAI.Codex_` → `<PROGRAMFILES>.../OpenAI.Codex_`。这样保留所有述评含义且去除个人标识。**本报告仅给建议，不改文件。**

---

## 五、未解决问题 / 待确认

1. **C 类选择未固化**：会话无"ChatGPT 已选定 C"清单。本清单给推荐 20 里程碑，需确认（否则按 `536 = 516 + 20` 计，若改则总数随之）。
2. **`DQ_B0_COMPARISON_DETAIL.csv` 归属**：已排除于首提交，但未删除（A3 之后可由人工决定归档或丢弃；本任务不删）。
3. **D/E/REVIEW 157 份的归档落点**：A1 建议独立归档，但 A3 仅保证其**不进 Git 提交**；归档目录尚未指定（不属本任务）。
4. **S0/S1 22 处路径改写**：建议方案如上，实际改写是否执行按 A 阶段约定（建议 A4/A 收尾时落地，届时可形成占位替换 commit）。

---

## 六、是否具备进入 A4 的条件

**结论：具备进入 A4（首次提交执行）的条件。**

依据：
- 白名单精确到文件/目录（536 文件），源码/测试/Fixtures 完整（**无遗漏、无误排**）。
- 排除清单完整：正式交付/历史证据/SQLite/临时输出/D-E-REVIEW/CSV/侦察脚本/凭据环境全部不含。
- 安全检查通过：代码与 fixtures **0 凭据命中**；配置仅含 `.example.json` 安全模板。
- 痛点修正：已纠正 A1/A2 对 S0/S1 绝对路径处数的低估（现 22 处，PATH_REFERENCE_ONLY）。

**A4 建议动作**：`git init`（或先确认分支/远程策略）→ 按上表白名单**显式 `git add`**（含 3 清单：源码 443 + A+B 73 + C 20）→ 复核 `git status` 确认无 D/E/REVIEW、CSV 与无关数据渗入 → 首提交 message 含 A 系列上下文 → 复查 S0/S1 绝对路径（若决定改写，应在首次或紧接提交中落地）。

---

## 边界声明

本阶段仅新增本清单报告；未执行 `git init`/`git add`/commit；未修改 `.gitignore` 及任何既有文件；未触碰正式交付、current_run、Frozen Core、Notion；未移动/删除/清理数据。完成后已停止，等待验收。
