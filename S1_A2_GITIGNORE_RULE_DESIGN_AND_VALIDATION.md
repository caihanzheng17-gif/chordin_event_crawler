# S1-A2：GitIgnore 规则设计与落地验证

- 目标：为 Chordins 首次 Git 初始化建立正式 `.gitignore`，界定源码仓库 / Fixtures / 正式运行数据 / Agent 环境的纳入与排除边界。
- 交付物：仓库根目录 `.gitignore`（已实际创建）+ 本设计验证报告。
- 验证方法：在 `$CLAUDE_JOB_DIR/tmp` 建立**临时 git 验证仓库**（任务允许的"不改变正式仓库状态"方式），将同一份 `.gitignore` 放入，用 `git check-ignore --no-index` / `--stdin -z` 对**真实仓库全部 1706 个文件**逐项匹配，得出实际纳入 / 排除集合。
- 边界遵守：创建了仓库根 `.gitignore`；未执行 `git init`/`git add`/commit（正式仓库仍无 git）；未修改源码/Tests/Fixtures/任何既有文档；未移动/删除/清理数据；未触碰正式交付、current_run、Frozen Core、Notion。临时验证仓库仅存于 job tmp 目录，不落入正式仓库。

---

## 1. 目录结构基线（设计依据，只读复用 S0/S1/A1 盘点）

正式仓库根 = `<HOME>\Documents\Chordins\chordin_event_crawler\`，实测**顶层 1706 个文件**（递归全量）。结构为「仓库根 + 嵌套源码树」双特征：

| 区域 | 内容 | 处置 |
|------|------|------|
| 嵌套 `chordin_event_crawler/` | **实际源码包**：`sources/`(24 py)、`pipeline/`(29 py)、`models/`(3 py)、`tests/`(104 py)、`fixtures/`(99 html + 93 json 等)、`pyproject.toml`、`requirements.txt`、`README.md`、`SOURCE_TRUST_MATRIX.md` | **纳入 Git** |
| `scripts/` | 运行/工具脚本（62 py）+ `source_probe_config.example.json` | **纳入 Git** |
| 根 `*.py` drivers | `m6_ncpa_publish_driver.py`、`m7_bj_status_transition_driver.py` 等 6 个 | **纳入 Git** |
| 根 `*.md` 报告 | A+B 73 + C 类 + D/E（A1 分类） | **不 ignore（纳入候选）**，D/E 是否提交属 A3 的 `git add` 决策 |
| `M4_S3_RUNS/`、`M4_S3_CURRENT/` | 正式交付 + current_run 指针 | **排除** |
| `M4_S2_validation_output/`、`M4_S3_validation_output/`、`M4_S5_S2_rendered/` | 验证/渲染输出 | **排除** |
| 根点号运行目录 `.m*_run*`、`._m7_*`、`.phase2_*`、`.smh_*`、`.beijing_*`、`.recon_*` | 真实运行/证据/暂存 | **排除** |
| 根下划线证据目录 `_recon_tmp`、`_mct_recon`、`_shcm_recon`、`_wu_case_e_evidence`、`_m7_*`、`recon`、`chordin_recon`、`beijing_recon`、`bjrecon`、`bj_rec` 等 | 历史侦察/证据 | **排除** |
| 旧根 `m4_s5_s1_root_sIVxcE/` | `publish_driver.py` 为活动源码；其余为旧 M4 数据/输出 | **driver 纳入，数据目录排除** |
| SQLite/DB 投影 | `*.sqlite`/`*.sqlite3`/`*.db`（全为可重建投影） | **全局排除** |
| Agent 环境 | `.claude/`、`.codex/`、`.env`、凭证等（防御性，现仓库外） | **排除** |

---

## 2. .gitignore 规则草案（实际内容）

见仓库根 `.gitignore` 全文。分段结构：

```
# 1. Python 缓存 / 字节码 / 测试缓存（递归，任意目录）
__pycache__/   *.py[cod]   *.so   .pytest_cache/   .python-version   *.log
# 2. SQLite / DB 投影（递归）——均为可重建投影
*.sqlite   *.sqlite3   *.db
# 3. M4 正式交付与验证/渲染输出（仓库根）
/M4_S3_RUNS/  /M4_S3_CURRENT/  /M4_S2_validation_output/
/M4_S3_validation_output/  /M4_S5_S2_rendered/
# 4. 根历史运行/证据/recon/临时目录（根点号+下划线族）
/._m7_*/  /.m4_*/  /.m6_*/  /.m7_*/  /.phase2_*/  /.smh_*/
/.beijing_music_hall_run_*/  /.recon_*/  /.pytest_cache/  /._*
/_m7_*/  /_mct_recon/  /_recon_tmp/  /_shcm_recon/  /_wu_case_e_evidence/
/beijing_recon/  /bj_rec/  /bjrecon/  /chordin_recon/  /recon/
/_m6_ncpa_url.txt
# 5. 旧根 m4_s5_s1_root_sIVxcE —— 保留 publish_driver.py，仅排除其数据
/m4_s5_s1_root_sIVxcE/M4_S3_RUNS/  .../M4_S3_CURRENT/  .../M5_S2_S1_S2/
.../M5_S2_S3/  .../consume_result*.json  .../consume_stderr*.txt
# 6. 嵌套源码树内散料
/chordin_event_crawler/_recon_tmp/  .../_ev.txt  .../_wt.txt
.../_projdesp_struct.txt  .../_review_leyou_out.txt  .../.pytest_cache/
/chordin_event_crawler/sources/*.py.*   # 非活动 pre-fix 源码备份
# 7. Agent 个人环境与凭据（防御性）
.claude/  .claude.json  .codex/  .auth.toml  auth.json
*.pem  *.key  .env  .env.*
```

**关键设计约束（已落实、勿"简化"掉）：**
- **无任何全局 `*.ndjson` / `*.html` / `*.json` 忽略规则。** Fixtures 内含 99 html + 93 json（离线测试必需），数据排除仅通过上述目录级规则（M4_*、运行目录、证据目录）实现，从而不误排 Fixtures。
- **根 `*.md` 不 ignore**（A+B/C 需纳入；D/E 是否提交为 A3 的 add 决策，不属 ignore 范畴）。
- **旧根不整体忽略**：`m4_s5_s1_root_sIVxcE/publish_driver.py` 通过「仅排除其数据子目录 + 数据文件」精确保留，源码不受影响。

---

## 3. 关键路径逐项验证结果

使用临时验证仓库 `git check-ignore --no-index` 对**真实仓库全部 1706 个文件**逐项匹配（`--stdin -z` NUL 分隔，输出 0 异常）。

### 3.1 总体统计

| 指标 | 数量 |
|------|-----:|
| 仓库根真实文件总数（递归） | 1706 |
| **被忽略（将排除）** | **950** |
| **未被忽略（`git add .` 会纳入）** | **756** |
| check-ignore 输出异常 | 0 |

### 3.2 应纳入（未被忽略）验证 —— 全部通过

| 类别 | 验证对象 | 结果 |
|------|---------|------|
| 核心源码 | `sources/` 24 py（`szyyt.py`、`szso.py`、`probes.py` 等） | 未忽略 ✓ |
| Pipeline | `pipeline/` 29 py（`recommend.py`、`cross_source_matching.py`、`source_tracker.py` 等） | 未忽略 ✓ |
| Models | `models/` 3 py | 未忽略 ✓ |
| Tests | `tests/` 104 py | 未忽略 ✓ |
| Scripts | `scripts/` 62 py + `source_probe_config.example.json` | 未忽略 ✓ |
| 根 Drivers | 6 个根 `*.py` driver | 未忽略 ✓ |
| 旧根活动源码 | `m4_s5_s1_root_sIVxcE/publish_driver.py` | **未忽略 ✓**（数据已排除） |
| Fixtures | `fixtures/` 99 html + 93 json 全部在纳入集合 | 未忽略 ✓ |
| 源码树元数据 | `pyproject.toml`、`requirements.txt`、`README.md`、`SOURCE_TRUST_MATRIX.md` | 未忽略 ✓ |
| 文档（A+B 代表 + 全部根 .md） | 312 根 `.md`（含 S0/S1/A1 及各 A/B/C 报告） | **未忽略 ✓** |

### 3.3 应排除（被忽略）验证 —— 全部通过

| 类别 | 验证对象 | 结果 |
|------|---------|------|
| M4 正式交付 | `M4_S3_RUNS/<id>/*`、`M4_S3_CURRENT/current_run.json` | 忽略 ✓ |
| 验证/渲染输出 | `M4_S2_validation_output/*`、`M4_S3_validation_output/*`、`M4_S5_S2_rendered/*` | 忽略 ✓ |
| 运行证据 | `._m7_*`、`.m7_*_run_*`、`.m6_*`、`.phase2_*_run_*`、`.smh_*` 等（或含 `.ndjson`/`.sqlite`/`.html`） | 忽略 ✓ |
| SQLite 投影 | 任意 `.sqlite`/`.db` | 忽略 ✓ |
| 侦察/证据目录 | `recon/`、`chordin_recon/`、`beijing_recon/`、`bjrecon/`、`bj_rec/`、`_shcm_recon/`、`_mct_recon/`、`_wu_case_e_evidence/`、`_recon_tmp/` 等 | 忽略 ✓ |
| 旧根数据 | `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/`、`M4_S3_CURRENT/`、`M5_S2_*/`、`consume_*` | 忽略 ✓（driver 保留） |
| 源码树散料 | `chordin_event_crawler/_recon_tmp/`、`_ev.txt`、`_wt.txt`、`_projdesp_struct.txt`、`_review_leyou_out.txt`、`sources/*.py.*_backup_pre_fix` | 忽略 ✓ |
| 缓存 | `__pycache__/`、`*.pyc`、`.pytest_cache/`（含源码树与 fixtures 内） | 忽略 ✓ |
| 根散料文件 | `_m6_ncpa_url.txt`、`._proto_*.json`、`._bmh_*` | 忽略 ✓（后者经修复后确认） |
| Agent 环境 | `.env`、`.claude/` 等 | 忽略 ✓ |

### 3.4 纳入语义审查（无过宽/无误排）

- **Fixtures 无任何文件被误排**：被忽略的 fixtures 项仅 `fixtures/__pycache__/*.pyc`（字节码缓存，正确）。99 html + 93 json 全保留。
- **源码无任何 `.py` 被误排**：被忽略的 `.py` 共 25 个，全部位于点号证据/运行目录（`._m7_*`、`.recon_tmp/`）或为 `__pycache__` 字节码——均为一次性侦察/验证散稿或编译缓存，非准则源码。
- **无过宽全局扩展规则**：未写 `*.ndjson`/`*.html`/`*.json` 全局忽略；数据仅经目录级规则排除。
- **根点号规则 `/_._` 仅匹配根隐藏项**（经核全部为运行/证据，无源码），不影响嵌套 `chordin_event_crawler/`。
- **纳入集合无意外运行数据**：除 2 项见 §3.5 外，非 fixtures 数据扩展（ndjson/sqlite/db/html/json/js）在纳入集合中为 0。

---

## 4. 应纳入 / 应排除的代表性路径

### 4.1 应纳入（代表性）
```
chordin_event_crawler/sources/szyyt.py           # Adapter 源码
chordin_event_crawler/pipeline/recommend.py      # 推荐 Pipeline
chordin_event_crawler/models/event.py            # 模型
chordin_event_crawler/tests/test_szyyt_adapter.py# Tests
chordin_event_crawler/fixtures/szyyt/page.html   # 离线 Fixture（html 保留）
chordin_event_crawler/fixtures/sso/x.json        # 离线 Fixture（json 保留）
chordin_event_crawler/pyproject.toml / requirements.txt
scripts/run_szyyt.py                             # 主链运行脚本
m6_ncpa_publish_driver.py / m7_bj_status_transition_driver.py   # 根 driver
m4_s5_s1_root_sIVxcE/publish_driver.py           # 旧根活动源码（保留）
S0/S1/S1_A1*.md、各 A+B/C 报告                     # 文档（根 .md 全保留）
```

### 4.2 应排除（代表性）
```
M4_S3_RUNS/20261204-233607-566610/**              # 正式交付（含 inputs ndjson/csv/manifest）
M4_S3_CURRENT/current_run.json                    # 指针
M4_S5_S2_rendered/**                              # 渲染输出
._m7_bmh_recapture_prep/*.sqlite                  # 运行 SQLite 投影
.m7_szdjy_real_run_20261203/*.ndjson              # 运行证据
recon/ / chordin_recon/ / beijing_recon/ / bjrecon/ / _shcm_recon/  # 侦察证据
m4_s5_s1_root_sIVxcE/M4_S3_RUNS/**  M4_S3_CURRENT/**  M5_S2_*/**   # 旧根数据
chordin_event_crawler/_recon_tmp/**  _ev.txt  sources/*.py.*_backup # 源码树散料/备份
__pycache__/**  *.pyc  .pytest_cache/  *.sqlite  *.db  .env          # 缓存/投影/环境
```

---

## 5. 无法确定 / 尚待人工决定事项

1. **`DQ_B0_COMPARISON_DETAIL.csv`（根，5.8KB，2026-09-21）**：非 fixtures、非源码的单次数据比对产物，被 `DQ_B0_*` 报告引用。按"不确定先保留"原则**未排除**，将随 `git add .` 纳入。需人工决定：作为数据 baseline 保留提交，还是在 A3 提交时排除。
2. **根 `.md` 全部 312 份未被忽略**：本 `.gitignore` 刻意不忽略（保证 A+B 73 + 精选 C 可纳入）。D 类 154 份与 E 类 2 份的最终提交与否，是 A3 `git add <file>` 的显式选择，**不是 ignore 范畴**。若要求这些不进入版本库，须在 A3 用显式白名单，而非在本 `.gitignore` 加宽泛规则。
3. **`scripts/source_probe_config.example.json`**：`.example.json` 模板（非真实凭据，`example` 后缀），已纳入且应纳入；无需处理，仅备案。
4. **旧根侦察目录内的 3 个 `.py`**（`_mct_recon/mct_query.py`、`retry_swychd.py`、`_recon_tmp/_verify_wu.py`）：属一次性侦察脚本，随目录整体排除。若人工认为其中某个应保留，需单独 `!` 例外——默认不保留。

---

## 6. 是否具备进入 A3 的条件

**结论：具备进入 A3（Git add 阶段）的条件。**

理由：
- `.gitignore` 已在正式仓库根落地；950 项正确排除、756 项正确纳入，**0 项源码/Fixture 误排，0 项运行数据意外纳入**（唯一悬而未决的仅为 1 个根 CSV，归为人工决定项，不构成阻塞）。
- 旧根 `publish_driver.py` 活动源码精确保留，旧根数据精确排除，符合"旧根不整体忽略"要求。
- 未用全局 ndjson/html/json 忽略，Fixtures 完整（99 html + 93 json）可提交。
- 未创建实际 git、未 add、未 commit；正式仓库状态未受影响（临时验证仓库仅在 job tmp）。

**A3 建议动作**：`git init` → 用**显式白名单** `git add`（源码树 `chordin_event_crawler/` + `scripts/` + 根 drivers + 选定 C 类，根 `.md` 按 B/C 白名单逐个 add；D/E 报告不入 add 清单）→ 复核 `git status` 确认 `DQ_B0_COMPARISON_DETAIL.csv` 与 312 根 `.md` 中 D/E 均未误入 → 首提交。

---

## 边界声明

本次仅创建了仓库根 `.gitignore` 与在 job tmp 目录创建临时验证仓库；未对正式仓库执行 `git init`/`git add`/commit；未修改源码、Tests、Fixtures、任何既有文档；未移动/删除/清理数据；未触碰正式交付、current_run、Frozen Core、Notion。完成后已停止，等待验收。
