# 文档归档整理报告

- **日期**：2026-12-11
- **任务**：整理仓库根目录大量历史交付 Markdown，建立 `docs/` 目录体系，保留全部有效记录、Git 历史与文档引用关系。
- **方式**：全部使用 `git mv`（Git rename detection 识别移动），未删除、未合并、未修改任何历史报告结论；仅修复因路径移动而失效的内部链接。
- **关联**：本任务与 `V1_ARCHITECTURE_CONSISTENCY_VERIFICATION_20261211.md`（架构验证）并行完成。

---

## 一、整理前 → 整理后目录结构

**整理前**：根目录堆积 346 个 Markdown + 数据/脚本资产，无 `docs/`。

**整理后**：

```
根目录/
  README.md                              （仓库入口，保留）
  V1_ARCHITECTURE_CONSISTENCY_VERIFICATION_20261211.md   （本次新增）
  DOCUMENTATION_REORGANIZATION_REPORT_20261211.md        （本次新增）
docs/
  README.md                              （本次新增，文档库入口索引）
  architecture/                          （6）
  delivery/
    national/                            （13）
    cities/
      beijing/  shanghai/  guangzhou/    （45 / 37 / 19）
      tianjin/  hongkong/  shenzhen/     （6 / 8 / 15）
      other/                             （4：南京/武汉等）
  sources/                               （15）
  verification/                          （7）
  archive/                               （170）
```

（括号内为该目录内 Markdown 数量；总 = 345 个移动文档 + 3 个本次新增文档：2 份根目录报告 + `docs/README.md` 索引。）

---

## 二、移动文件总数与分类统计

| 分类 | 目录 | 数量 | 说明 |
|---|---|---|---|
| 历史阶段系列 | `docs/archive/` | 170 | `V1.x`、`BJ_SH_S?*`、`M1`–`M5` 早期、`PHASE2`、`RUNTIME_DATA_LAYER_PHASE1`、`S1` 首次提交、`MAC`、`DQ`、`H1-V2` 等已完成/收口系列 |
| 城市交付与来源 | `docs/delivery/cities/*` | 134 | 北京 45、上海 37、广州 19、深圳 15、香港 8、天津 6、其他 4 |
| 全国交付/收尾 | `docs/delivery/national/` | 13 | 全国来源关闭、Wu 全国项目线索交付、来源主链收尾、城市储备地图、Source Roadmap/Portfolio |
| 来源通用 | `docs/sources/` | 15 | Cross-Source Matching、Source Lifecycle Tracker、Source Trust Matrix、Wu/KAJIMOTO 相关、覆盖基线 |
| 架构/设计/规则 | `docs/architecture/` | 6 | GLOBAL 审计、Runtime Data Layer 提案/设计、S0/S2 基线 |
| 验证/审计/评估 | `docs/verification/` | 7 | 北京/上海覆盖与数据质量评估、只读核对 |
| **移动合计** | | **345** | 另新增 3 份：2 份根目录交付报告 + `docs/README.md` 索引 |

---

## 三、保留根目录的文件及原因

| 文件 | 原因 |
|---|---|
| `README.md` | 仓库入口核心文档（保留，任务 4.3 明确要求） |
| `V1_ARCHITECTURE_CONSISTENCY_VERIFICATION_20261211.md` | 本次架构验证交付报告（明确要求放仓库根目录，见任务 3.9） |
| `DOCUMENTATION_REORGANIZATION_REPORT_20261211.md` | 本次文档整理交付报告（明确要求新增，见任务 4.6） |

---

## 四、修复的链接

移动前先检查全部内部相对链接（脚本/代码不依赖根目录报告路径，已核实）。移动后共发现 **6 处失效的 Markdown 相对链接**（跨 3 个文件）并修复：

1. `docs/delivery/cities/beijing/M7_BEIJING_ENSEMBLE_PROMOTER_COVERAGE_REVIEW.md` → 4 处指向 `docs/sources/M7_WU_*`（Case E ×2、Related Source、KAJIMOTO Case D），加前缀 `../../sources/`。
2. `docs/delivery/national/SOURCE_IMPLEMENTATION_ROADMAP.md` → 1 处指向 `M7_SHANGHAI_SOURCE_PHASE_CLOSEOUT.md`（现 `cities/shanghai/`），加前缀 `../cities/shanghai/`。
3. `docs/delivery/national/M7_ZHONGYAN_GRAND_THEATRE_S10_CANDIDATE_VALIDATION.md` → 1 处指向 `M7_BEIJING_chordins-whlyj-validation-report.md`（现 `cities/beijing/`），加前缀 `../cities/beijing/`。

修复后全量校验（基于暂存 index）：**扫描到 7 个相对 `.md` 链接，失效 = 0**。（跨目录失效即上述 6 处；其余为移动后仍有效的同目录链接。）

> 注：部分文档正文以反引号 code span 形式提及文件名（叙述性引用，非 Markdown 链接），本次未改动其原始表述，以保持报告结论原样。

---

## 五、未安全移动的文件（保留原处的数据/代码资产）

以下**非 Markdown**文件未移动，且不依赖被移动文档路径：

- 代码：`*.py`（顶层 `verify_status_diff.py`、驱动脚本等）、`chordins_core/`、`scripts/`、`tests/`
- 数据：`*.db`（含 `wu_national_project_leads.db`）、`M4_S3_CURRENT/`、`M4_S3_RUNS/`、`*.json`、`*.csv`
- 配置文件：`.gitignore`、`.python-version`、`pyproject.toml`、`requirements.txt`、`uv.lock`
- 说明：部分 `chordins_core/sources/*.py` docstring 里以纯文本提及历史报告名（如 `gzdjy.py`/`hkaf.py`/`hkphil.py`/`lcsd.py`）。这些是代码注释/文档字符串，**不通过路径读取文件**，属叙述性引用，移动后不影响运行；为遵守"不改报告结论/不扩大改动"边界，未改动这些 docstring。

---

## 六、Git 历史保留情况

- 全部 345 个移动均由 `git mv` 完成，其中 **342 个为 100% 相似 rename（R100，零内容改动）**，另 **3 个 rename 含仅 6 处失效链接的小幅修正**（ENSEMBLE R097、ZHONGYAN_R095、SOURCE_ROADMAP R099，均为文件内少量链接文本替换，内容实质性不变）。
- `git diff --cached --name-status` 精确口径：**345 条 rename（342×R100 + 3×R097/095/099）+ 3 条新增（A）**。
- **无文件被删除**：所有历史报告 100% 保留在新目录，Git 历史、内容、结论完整。
- 新增 3 份文档（2 份根目录报告 + `docs/README.md`）均已暂存，未 commit。

---

## 七、最终 Git 状态（截至汇报）

- 分支：`master`（无新 commit，未 push）
- 变更构成（`git diff --cached --name-status`）：**345 条 rename（342×R100 + 3×R097/095/099，仅 6 处无效链接文本修正） + 3 条新增（A：2 份根目录报告 + `docs/README.md`）**
- 根目录仅剩：`README.md` + 本次 2 份新报告
- 非 Markdown（代码/数据/配置）0 改动；`README.md` 0 改动
- 归档前后根目录 Markdown 数量：**346 → 3**（`README.md` + `V1_ARCHITECTURE_CONSISTENCY_VERIFICATION_20261211.md` + `DOCUMENTATION_REORGANIZATION_REPORT_20261211.md`）
- 是否修复全部内部链接：**是**（相对 `.md` 链接扫描 7、失效 0）
- 是否存在无法安全移动的文件：**无**（所有 Markdown 均已安全移动；数据/代码资产本就不属于文档归档范围）

---

## 八、维护约定（落地方案）

- 后续新历史报告一律写入 `docs/` 相应子目录，不堆放根目录。
- 根目录仅保留仓库入口文档与明确的统一交付报告。
- 详见 `docs/README.md`（文档库索引，含当前交付状态导览）。
