# S1-A4-1：首次 Git 提交前准备 — 完成报告

- 任务：①替换 S0/S1 盘点报告中已核实的 22 处个人绝对路径为占位符；②核实 A1 主/补充报告在 A+B 73 中的归属；③将 A2/A3 及推荐 C 20 纳入最终清单并生成精确 manifest；④核对差异/残留/白名单/排除。生成本完成报告。
- 边界遵守：未 `git init`/add/commit；未修改 `.gitignore`；除 S0/S1 两文件外未改任何既有文件；未触碰正式交付/current_run/Frozen Core/Notion；未移动/删除/清理数据。

---

## 一、路径替换结果（S0 / S1）

### 1.1 实际替换数量与"22"核对

| 文件 | 替换前实况 | 替换后残留 |
|------|-----------|-----------|
| `S0_ENGINEERING_STRUCTURE_AND_DATA_SPACE_INVENTORY.md` | `<HOME>` 出现 **4 处** | **0** |
| `S1_ENGINEERING_ASSET_AND_AGENT_ENVIRONMENT_INVENTORY.md` | `<HOME>` 出现 **18 处**（17 行） | **0** |
| **合计** | **22 处** | **0** |

- **实际数量 = 22，与任务所述一致**，未自行扩大或缩小。
- 全部替换为 `<HOME>`（保留原反斜杠/正斜杠风格）：`<HOME>\...` → `<HOME>\...`、`<HOME>/...` → `<HOME>/...`、裸 `<HOME>` → `<HOME>`；仓库内描述测试硬编码处 `<HOME>/Documents/Chordins/...` → `<HOME>/Documents/Chordins/...`。

### 1.2 修改位置清单（22 处）

**S0（4）：** L4、L19、L20、L153。
**S1（18）：** L4、L63、L71、L101、L139、L145×2、L157、L168、L173、L208、L235、L247、L291、L301(仅 `CODEX_HOME` 段)、L302、L303、L351。

### 1.3 报告差异 / 未纳入"22"的残留个人路径（**未修改，待决**）

任务授权修改范围为**仅 S0/S1 两文件中已核实的 22 处 `<HOME>`**。经全仓核对，如下残留**不在该 22 内**，按"不自行扩大修改"原则**均未改动**，如实上报：

**(a) S1 内 `<PROGRAMFILES>\WindowsApps\OpenAI.Codex_<ver>\` 个人安装路径 3 处**（L122、L301、L351）：

| 行 | 内容 | 建议占位 |
|----|------|---------|
| L122 | 硬编码大量 C 盘绝对路径 `<PROGRAMFILES>\WindowsApps\OpenAI.Codex_26.1123.13983.0_x64__2p2nqsd0c76g0\...` | `<PROGRAMFILES>\WindowsApps\OpenAI.Codex_<ver>\...` |
| L301 | `<PROGRAMFILES>\WindowsApps\OpenAI.Codex_26.1123.13983.0_x64__...\` | `<PROGRAMFILES>\WindowsApps\OpenAI.Codex_<ver>\...` |
| L351 | **先解除所有 `<HOME>` 与 `<PROGRAMFILES>\WindowsApps\OpenAI.Codex_<ver>`** | `<PROGRAMFILES>\WindowsApps\OpenAI.Codex_<ver>` |

**(b) 仓库其它 .md 中的 `<HOME>`（非 S0/S1）** —— **重要**：
- **38 份首次提交 manifest 内文档**（A=12/B=22/C=4 类）仍含 `<HOME>`（多为文档正文的规范绝对路径，如 `H1-V2_A2P_FREEZE_RECORD.md` "工程根目录（规范绝对路径）"、`M4_S5_S2_S1_READ_ONLY_RENDERER_DESIGN.md` 等），**会把这些个人路径带入首提交**。
- 另有 **49 份排除文档**（D=32/REVIEW=1/C-excluded=16）含该串（不入 manifest）。
- 这些均**不在 22 处授权范围内**，未改；是否在 A4-2 前批量替换为 `<HOME>` 需人工授权（见 §五）。

> (a)(b) 均建议后续统一替换（`<HOME>` / `<PROGRAMFILES>`），但**本阶段不扩大范围**。

---

## 二、A1 主/补充报告的 A+B 归属核实

| 文件 | 是否在 A+B 73（S1-A1 基线） | 实际性质 |
|------|:---:|------|
| `S0_ENGINEERING_STRUCTURE_AND_DATA_SPACE_INVENTORY.md` | **是（A）** | 核心盘点，已在 73 |
| `S1_ENGINEERING_ASSET_AND_AGENT_ENVIRONMENT_INVENTORY.md` | **是（A）** | 核心盘点，已在 73 |
| `S1_A1_ROOT_MARKDOWN_CLASSIFICATION.md` | **否** | A 类核心分类文档；**A1 报告生成晚于基线分类，未入 73** |
| `S1_A1_SUPPLEMENT_PATH_AND_COUNT_VERIFICATION.md` | **否** | A 类补充核心文档；同上 |

**结论**：A1 主报告与补充报告**不在** A+B 73（因 73 为冻结基线），但按其内容属 **A 类核心文档**，已作为"A 系列新报告"加入最终首次提交清单。

---

## 三、最终首次提交清单（精确 manifest）

### 3.1 组成与数量

| 类别 | 数量 |
|------|-----:|
| 源码包/配置/`.gitignore`（sources+pipeline+models+tests+fixtures+scripts+根 drivers+旧根 driver+pyproject/requirements 等） | **443** |
| A+B 文档（S1-A1 基线 73） | **73** |
| 推荐 C 里程碑文档（20 份，见 §3.3） | **20** |
| A 系列新报告（S1_A1 主/补充、S1_A2、S1_A3） | **4** |
| **小计（不含本报告）** | **540** |
| 本 A4-1 完成报告 | +1 |
| **首次提交预计文件数** | **541** |

精确 manifest（540 项，去重）已生成：`<HOME>\.claude\jobs\4a52391e\tmp\gitignore-verify\_a41_manifest.txt`（正式提交时须以此为准，并追加本报告）。

### 3.2 源码/配置 443 明细（已验证在纳入集合）
- `chordin_event_crawler/sources/` 24、`pipeline/` 30、`models/` 3、`tests/` 104、`fixtures/` 205、源码树根级（pyproject/requirements/README/SOURCE_TRUST_MATRIX/V1.4-B1/V12）6
- `scripts/` 63、根 `*.py` drivers 6、`m4_s5_s1_root_sIVxcE/publish_driver.py` 1、`.gitignore` 1

### 3.3 推荐 C 里程碑（20）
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

### 3.4 排除清单（自 A3 沿承，不含于 manifest）
- `M4_S3_RUNS/`、`M4_S3_CURRENT/`、`M4_S?*/validation_output/`、`M4_S5_S2_rendered/`
- 历史 NDJSON / SQLite / 运行证据 / 临时输出（点号族 + `recon`/`chordin_recon`/`beijing_recon`/`_shcm_recon`/`_mct_recon`/`_wu_case_e_evidence` 等）
- 旧根数据 `m4_s5_s1_root_sIVxcE/{M4_S3_RUNS,M4_S3_CURRENT,M5_S2_*,consume_*}`
- **D/E/REVIEW 类 Markdown（157）**、**`DQ_B0_COMPARISON_DETAIL.csv`**
- 一次性侦察 `.py`（`.recon_tmp/*.py`、`_mct_recon/*.py`、`_recon_tmp/_verify_wu.py` 等）
- 缓存/日志/SQLite 投影/Agent 凭据与个人环境

---

## 四、差异 / 残留 / 边界核对

1. **替换差异**：S0/S1 中 22 处 `<HOME>` 全部替换为 `<HOME>`，0 残留；S0/S1 其余内容未动。
2. **残留个人路径**：S1 内 3 处 `<PROGRAMFILES>\WindowsApps\OpenAI.Codex_<ver>` + **仓库其它 manifest 内 38 份 A/B/C 文档含 `<HOME>`**（均不在 22 授权范围，未改，待决 → §一.3、§五）。
3. **仅修改文件**：本阶段用 Edit 工具**只改 S0 与 S1** 两文件；`.gitignore`、源码、Tests、Fixtures、其它报告均未改。
4. **A+B 归属**：S0/S1 盘点在 73；A1 主/补充报告不在 73（基线冻结）但按 A 类加入清单（§二、§三）。
5. **白名单/排除**：manifest 541（含本报告）与排除清单详见 §三，无 D/E/REVIEW、CSV 混入。

---

## 五、未解决问题 / 待确认

1. **其余文档中的个人路径（重点）**：**38 份 manifest 内 A/B/C 文档仍含 `<HOME>`**（正文规范绝对路径），如不处理将带入首提交；另有 3 处 `<PROGRAMFILES>\WindowsApps\OpenAI.Codex_<ver>`。这些均不在 22 处授权范围内、未改。**需人工授权**在 A4-2 前是否统一替换为 `<HOME>`/`<PROGRAMFILES>`（或接受带路径提交、或从清单剔除）。
2. **A1 主/补充（及 A2/A3/A4）报告**作为 A 类新增加入清单——原 A+B 73 为冻结基线未含，需确认接受其计入首提交。
3. **C 类 20 份**为推荐子集，若 ChatGPT 另有选定集合可替换（总数随之调整）。
4. **`DQ_B0_COMPARISON_DETAIL.csv` 归档落点**：已排除出首提交，归档位置未指定。

---

## 六、是否具备进入 A4-2（执行提交）的条件

**结论：具备（带 1 项需授权的去标识决策）。**

- S0/S1 的 22 处个人路径已去标识（0 残留）、语义保留，符合授权范围。
- manifest 精确到文件（541 含本报告），源码/测试/Fixtures 完整无遗漏、无误排，排除清单完整；A 系列报告归属已核实并纳入；安全（0 凭据，承 A3 复核）未因本次改动改变。
- **待授权项**：38 份 manifest 内 A/B/C 文档仍含 `<HOME>` 正文路径 + 3 处 Program Files 路径。若要求首提交零个人路径，须先经授权做批量 `<HOME>`/`<PROGRAMFILES>` 替换（一对一，属独立改动）；否则可接受带路径提交并在后续清理。
- 建议 A4-2：`git init` → 按 manifest 显式 `git add` → `git status` 复核（确认 D/E/REVIEW、CSV、残留个人路径、仓库外环境均不进入）→ 首提交 message 含 A 系列上下文。

---

## 边界声明

本阶段仅修改 S0/S1 两文件中已核实的 22 处路径（0 扩范围），并新增本报告；未 `git init`/add/commit；未修改 `.gitignore`；未触碰正式交付/current_run/Frozen Core/Notion；未移动/删除/清理数据。完成后已停止，等待验收。
