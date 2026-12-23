# 仓库根目录结构全面整理与 GitHub 同步验收报告

- **日期**：2026-12-11
- **仓库**：`C:\Users\98593\Documents\Chordins\chordin_event_crawler`（远端：`caihanzheng17-gif/chordin_event_crawler`，分支：`master`）
- **前序基线**：`393368f`（已将 345 个历史 Markdown 移入 `docs/`，但当时尚未推送至远端，且根目录仍遗留散落报告、CSV、一次性驱动/验证脚本及历史嵌套目录）
- **本轮目标**：彻底清理仓库根目录与远端可见顶层目录，仅保留项目入口、构建配置与四大规范目录（`chordins_core/`、`docs/`、`scripts/`、`tests/`），修复受影响路径与链接，保护 DP 的 P1 未提交工作及 Frozen Core / 正式数据，并安全同步至 GitHub。

---

## 一、整理前根目录追踪文件清单及数量

整理前（`HEAD = 393368f`）Git 追踪的根目录顶层条目共 **15 个文件 + 6 个目录（合计 21 个顶层条目）**：

- **保留的入口与配置（6 个文件）**：
  - `.gitignore`
  - `.python-version`
  - `README.md`
  - `pyproject.toml`
  - `requirements.txt`
  - `uv.lock`
- **散落在根目录的文档与数据文件（3 个文件）**：
  - `DOCUMENTATION_REORGANIZATION_REPORT_20261211.md`
  - `V1_ARCHITECTURE_CONSISTENCY_VERIFICATION_20261211.md`
  - `DQ_B0_COMPARISON_DETAIL.csv`
- **散落在根目录的脚本文件（6 个文件）**：
  - `m6_ncpa_publish_driver.py`
  - `m6_ncpa_source_url_fix_driver.py`
  - `m7_bj_status_transition_driver.py`
  - `m7_bmh_redelivery_driver.py`
  - `verify_status_diff.py`
  - `verify_status_projection.py`
- **规范目录（4 个）**：`chordins_core/`、`docs/`、`scripts/`、`tests/`
- **历史遗留嵌套/临时根目录（2 个追踪目录，共 3 个文件）**：
  - `chordin_event_crawler/`（内含 `V1.4-B1_SOURCE_TECH_RECON.md`、`V12_SOURCE_TRUST_AUDIT_REPORT.md`）
  - `m4_s5_s1_root_sIVxcE/`（内含 `publish_driver.py`）

---

## 二、整理后根目录追踪文件清单及数量

整理后（含本报告提交前及最终状态）Git 追踪的根目录顶层条目共 **6 个文件 + 4 个目录（合计 10 个顶层条目）**：

```text
chordin_event_crawler/
├── .gitignore
├── .python-version
├── README.md
├── pyproject.toml
├── requirements.txt
├── uv.lock
├── chordins_core/
├── docs/
├── scripts/
└── tests/
```

根目录追踪文件由 **15 个 → 6 个**，顶层追踪目录由 **6 个 → 4 个**，消除了全部散落脚本、报告、CSV 与历史嵌套目录。

---

## 三、各分类目录及移动文件数量

本次共使用 `git mv` 迁移 **12 个追踪文件**：

| 目标目录 | 移动数量 | 移入文件 |
|---|---:|---|
| `docs/verification/` | 2 | `DOCUMENTATION_REORGANIZATION_REPORT_20261211.md`、`V1_ARCHITECTURE_CONSISTENCY_VERIFICATION_20261211.md`（另新增本报告 `REPOSITORY_STRUCTURE_CLEANUP_REPORT_20261211.md`） |
| `docs/archive/` | 3 | `DQ_B0_COMPARISON_DETAIL.csv`、`chordin_event_crawler/V1.4-B1_SOURCE_TECH_RECON.md`、`chordin_event_crawler/V12_SOURCE_TRUST_AUDIT_REPORT.md` |
| `scripts/` | 7 | `m6_ncpa_publish_driver.py`、`m6_ncpa_source_url_fix_driver.py`、`m7_bj_status_transition_driver.py`、`m7_bmh_redelivery_driver.py`、`verify_status_diff.py`、`verify_status_projection.py`、`m4_s5_s1_root_sIVxcE/publish_driver.py`（重命名为 `scripts/m4_s5_s1_publish_driver.py`） |
| **合计** | **12** | 全部保留 Git rename 历史 |

---

## 四、代码、配置、测试、脚本移动情况

- **`chordins_core/`**：未作任何结构调整，完全遵守 `pyproject.toml` 包发现配置（`chordins_core`、`models`、`pipeline`、`sources` 及排除打包的 `fixtures`）。
- **`tests/`**：未移动测试文件，仅更新 `tests/test_m7_bj_status_transition_driver.py` 中对被移动驱动脚本的路径引用。
- **`scripts/`**：接收全部 6 个根目录一次/验证驱动及 `m4_s5_s1_root_sIVxcE/publish_driver.py`（以 `m4_s5_s1_publish_driver.py` 命名入库）。
- **配置文件**：`.gitignore`、`.python-version`、`pyproject.toml`、`requirements.txt`、`uv.lock` 均保留在根目录未改动。

---

## 五、文档链接和代码路径修复

1. **`scripts/m7_bj_status_transition_driver.py`**：`ROOT = Path(__file__).resolve().parent` → `Path(__file__).resolve().parents[1]`。
2. **`tests/test_m7_bj_status_transition_driver.py`**：加载路径 `ROOT / "m7_bj_status_transition_driver.py"` → `ROOT / "scripts" / "m7_bj_status_transition_driver.py"`。
3. **`scripts/verify_status_projection.py`**：`sys.path.insert(0, 'chordin_event_crawler')` → `sys.path.insert(0, str(Path(__file__).resolve().parents[1]))`。
4. **`docs/README.md`**：将近期验证报告链接由 `../V1_ARCHITECTURE_CONSISTENCY_VERIFICATION_20261211.md` 与 `../DOCUMENTATION_REORGANIZATION_REPORT_20261211.md` 更新为 `verification/...`，并补充本报告链接。
5. **`docs/delivery/cities/beijing/M7_BEIJING_ENSEMBLE_PROMOTER_COVERAGE_REVIEW.md`**：修复 4 处跨目录相对链接 `../../sources/M7_WU_*` → `../../../sources/M7_WU_*`。
6. **`README.md`**：在保留原 V1 历史说明的前提下，补充了清晰的 `Repository Structure` 导航索引（覆盖 `chordins_core/`、`scripts/`、`tests/`、`docs/README.md` 及各文档子目录）与 `Quick Start`。

---

## 六、测试与静态检查结果

1. **`git diff --check`**：通过（仅 Windows CRLF 换行提示，无空白错误）。
2. **Python 包导入验证**（`.venv\Scripts\python.exe`）：`import chordins_core` 及 Frozen Core 模块（`event`、`dedup`、`identity`、`event_diff`、`event_lifecycle`、`quality_flags`、`validate`）均导入成功。
3. **定向测试**：`pytest tests/test_m7_bj_status_transition_driver.py -v` → **4 passed**。
4. **全量测试（排除 DP P1 进行中测试）**：
   `pytest --ignore=tests/test_wu_project_lead_p1.py -q` → **1848 passed, 3 skipped in 27.41s**。
   （注：3 个 skipped 为 Windows 环境下无符号链接权限导致的历史已知跳过：`test_m4_s4_s2_read_current.py:264`、`test_render_m4_s3_current.py:772`、`test_v17_candidate_export_cli.py:330`。基线运行含 DP 进行中的 `tests/test_wu_project_lead_p1.py` 时有 2 个 DP WIP 失败，已按约定隔离不纳入本次范围。）
5. **Markdown 相对链接检查**（`README.md` + `docs/` 全部 `.md`）：除 2 处历史文内非文件链接 `[ycxm](ycxm)` 外，其余文档相对路径在新增本报告后全部有效。

---

## 七、Frozen Core 与正式数据保护验证

- **Frozen Core**：`git status --short` 验证 `chordins_core/models/event.py`、`chordins_core/pipeline/dedup.py`、`identity.py`、`event_diff.py`、`event_lifecycle.py`、`quality_flags.py`、`validate.py` 均 **0 修改**。
- **正式 delivery 指针**：`M4_S3_CURRENT/current_run.json` 保持 `delivery_id = "20261210-145414-247553"` 未被修改。
- **正式数据与 SQLite**：`M4_S3_RUNS/`、`wu_national_project_leads.db` 未被修改。
- **DP P1 工作区**：`chordins_core/sources/wu_project_lead.py`、`tests/test_wu_project_lead.py`、`tests/test_wu_project_lead_p1.py`、`ARCHITECTURE_IMPLEMENTATION_PLAN_20261211.md` 全程未改动、未移动、未混入提交。

---

## 八、Git 提交记录

- 前序未推送提交（保留）：`393368f` — `docs: reorganize 345 root-level delivery/verification reports into docs/ hierarchy`
- 本轮整理提交：`0654a8d` — `chore: organize root docs, scripts, and stale dirs into docs/ and scripts/`（16 files changed: 12 renames + 4 path/index edits）
- 本验收报告提交：紧随 `0654a8d` 单独提交 `docs/verification/REPOSITORY_STRUCTURE_CLEANUP_REPORT_20261211.md`。

---

## 九、Push 结果

- 执行 `git push origin master` 成功将 `393368f` 与 `0654a8d` 推送至 `https://github.com/caihanzheng17-gif/chordin_event_crawler.git`（`66f8d3f..0654a8d master -> master`）。
- 通过 `git ls-tree --name-only origin/master` 验证远端根目录仅含 6 个文件与 4 个目录。

---

## 十、GitHub 网页端验收结果

- 已调用浏览器子代理实际访问 `https://github.com/caihanzheng17-gif/chordin_event_crawler`。
- **实测结果**：该仓库为 GitHub **私有仓库**，且当前浏览器会话未登录 GitHub（页面顶部显示 `Sign in`），GitHub 对未登录访问私有仓库返回 **HTTP 404（Page not found）**。
- **结论**：受限于未登录私有仓库权限，**未能完成 GitHub 网页端视觉验收**；远端实际内容已通过已认证的 `git push` 与 `git ls-tree origin/master` 核验确认。如需网页端目视确认，请在已登录 GitHub 的浏览器中打开上述链接查看。

---

## 十一、未处理文件及原因

1. **`ARCHITECTURE_IMPLEMENTATION_PLAN_20261211.md`**（根目录 untracked）：DP 正在使用的 P1 架构实施设计稿，按要求保留原位且未纳入本次提交。
2. **`chordins_core/sources/wu_project_lead.py`、`tests/test_wu_project_lead.py`、`tests/test_wu_project_lead_p1.py`**：DP 的 P1 进行中修改与新增测试，按要求保持原位未混入提交。
3. **`.gitignore` 忽略的本地运行时目录与文件**（如 `M4_S3_CURRENT/`、`M4_S3_RUNS/`、`wu_national_project_leads.db`、`.m4_*`、`.m6_*`、`.m7_*`、`.r1_*`–`.r4_*`、`._*`、`recon/`、`.venv/` 等）：均属于本地运行数据、正式产物或环境缓存，不纳入 Git 追踪，保持原位不动。
