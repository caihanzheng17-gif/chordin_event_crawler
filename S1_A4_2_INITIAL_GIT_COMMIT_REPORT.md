# S1-A4-2 首次 Git 提交执行报告

> 执行模型：DP（DeepSeek 系）。本报告记录 Chordins `chordin_event_crawler` **首次 Git 提交**的完整执行过程：路径去标识 → 清单固化 → `git init` → 显式逐项暂存 → 安全校验 → 首次提交。任务已按授权执行至完成，未继续 S1-D / S1-C。

---

## 1. Part 1 — 路径去标识（白名单再核 + 门改）

### 1.1 白名单重建（非依赖旧临时 manifest）
从 `.gitignore` 落地的“未忽略”真实文件集（`_notignored3.txt`，756 项经 `git check-ignore -z` 校验）+ `mdclass_final.json` 分类，重算唯一并集：

| 类别 | 计数 |
|---|---|
| source（源码/测试/驱动/配置） | 443 |
| A+B（工程决策/冻结记录） | 73 |
| C（精选阶段报告） | 20 |
| A-series（A1 主/A1 补/A2/A3/A4-1） | 5 |
| **清单唯一合计** | **541** |

逐条存在性通过、0 缺失、0 重复、0 跨类别重叠。

### 1.2 门改扫描 — 49 文件含个人路径
对全部 541 逐文件扫描，检出 **49 个文件**含个人设备路径：
- 45 份根 `.md`：正文规范绝对路径（`<HOME>`、`<HOME>`、`C:\Program Files\WindowsApps\OpenAI.Codex_<ver>`）。
- 4 个驱动 `.py`（`m6_ncpa_publish_driver.py`、`m6_ncpa_source_url_fix_driver.py`、`m7_bmh_redelivery_driver.py`、`m4_s5_s1_root_sIVxcE/publish_driver.py`）与 1 个测试（`tests/test_h1v1_program_cleanup_verification.py`）：以绝对路径硬编码运行时路径。

### 1.3 替换策略与统计
- **45 份 `.md`（20→具体 44 份命中去标识）**：字节级精确替换，仅命中已确认个人路径模式：
  - `<HOME>` / `<HOME>` → `<HOME>`；
  - `C:\Program Files\WindowsApps` → `<PROGRAMFILES>\WindowsApps`；
  - 补充处理：`<HOME>` 小写盘符、`C--Users-<HOME>`（Claude `.claude/projects` 目录编码形式，发生于 `S1_ENGINEERING` 5 处）→ 一律占位化；`S1_A1` 两处描述扫描口径的小写 `<HOME>` 同步去除。
- **5 份源码 `.py`（运行时依赖不破坏）**：为**保留运行时语义**，将硬编码绝对路径改为 `Path.home()` 等价构造（`Path.home()` 在本机即 `<HOME>`，语义完全一致），**非逻辑重构、不改 Frozen Core**。5 文件 `python -m py_compile` 全部通过。

**最终门改统计（49 文件）**：
- 45 份 `.md` 正文替换（其中 `S1_A1` 另补 2 处小写、`S1_ENGINEERING` 另补 5 处编码形式）；
- 4 驱动 + 1 测试改 `Path.home()` 等价；
- **不门改**：fixtures 中一例真实业务图片 ID（NCPA 图片文件名，含同名数字子串）——其为真实抓取数据值、非个人路径/非用户标识，门改将破坏 fixture，正确保留。

### 1.4 重扫确认（零残留）
以更严口径对 541 重新扫描：用户标识（含 `<HOME>` 编码段）、`C--Users-<HOME>`、裸 `Program Files\WindowsApps`、未带 `<PROGRAMFILES>` 前缀的 `Codex_<ver>`：
- **用户路径残留 = 0**（唯一含同名数字子串的是上述良性 fixture 图片 ID，非用户标识）。
- **WindowsApps/Codex**：全部为 `<PROGRAMFILES>\WindowsApps\OpenAI.Codex_<ver>` 正确占位（版本信息按规范保留）。

## 2. Part 2 — 清单固化
新建仓库工程记录 `S1_INITIAL_COMMIT_MANIFEST.md`（冻结 541 清单 + 网格组成 + 排除边界 + 完整性校验）。因本清单进入首提交，**首次工程基线提交 = 542 文件**（541 + 清单）。交付报告在此后作为独立提交（commit 2）落地，初始交付文档合计 **543**。计数字段已如实调整（去标识前基线 541 为 A-series 已含 A4-1 的口径）。

## 3. Part 3 — 首次 Git 提交执行

### 3.1 git init / 分支 / 身份
- `.git` 此前不存在（已确认）→ `git init` 成功，空仓库。
- `init.defaultBranch=master` → 分支 **master**。
- Git 用户身份**已配置**（`user.name=FerenczLi`、`user.email=caihanzheng17@gmail.com`）→ 未伪造、未设置，直接沿用。

### 3.2 显式逐项暂存（非选择性禁用）
- 构建精确 542 文件清单（541 manifest + `S1_INITIAL_COMMIT_MANIFEST.md`），全部存在。
- `git add --pathspec-from-file=<542枚举清单>`（**未使用 `git add .` / `git add -A`**）。
- 校验：`git diff --cached --name-only -z`（NUL 分隔免 shell 编码）与 542 意图清单**完全一致**：0 缺、0 多（含特殊字符文件名 em-dash / `×` / ü 均逐一对应）。
- 状态字母全部为 `A`（新增），合计 153,220 行插入。

### 3.3 安全校验（提交前逐项）
- **凭据扫描**：`api[_-]key/password/secret/token/bearer/private-key/auth/client-secret` 模式 → 仅 1 命中且为 `S1_ENGINEERING` 文档中**明示的占位 dummy 值**（"占位/本地 dummy 值，非真凭据"），非真实凭据 → **0 真实凭据**。
- **路径残留重扫（对暂存 542）**：对暂存内容再扫 → **0 残留**（良性 fixture 图片 ID 除外）。
- **Frozen Core / 正式交付未纳入**：无 `.ndjson`、`.sqlite`、`.db`、`current_run.json`、`M4_S3_RUNS/`、`M4_S3_CURRENT/` 数据入暂存；Frozen 关联命中均为源码（`read/render/publish/hint_m4_s3_current.py` 等）+ 评审文档，非交付数据。README CORE 冻结数据保持原状。
- **暂存外的 218 未跟踪文件**：全部为根 `.md` 分析与阶段报告（C 未选/D/E/REVIEW）+ 被排除的 `DQ_B0_COMPARISON_DETAIL.csv`；无源码、无 fixture、无数据、无隐藏/证据目录混入。实际交付/运行数据被 `.gitignore` 屏蔽，未出现在状态中。
- **Frozen Core 未改动**：本任务仅门改上述 5 份驱动/测试与 44 份报告文档，未触碰冻结数据、正式交付、`current_run.json`、历史归档。

### 3.4 首次提交
- **commit 1**（工程基线）哈希 **`ec2f161191113c96b76926b366d7e40be7262cda`**
- 时间：**2026-12-05 21:38:41 +0800**（author `FerenczLi`）
- 分支 **master**；文件 **542**（全新增）；提交信息含 Chordins 初始工程基线 + S1 治理上下文（路径去标识/排除边界/校验结论）。
- 未配置远程/推送/额外分支（按要求未做任何其它 git 操作）。

### 3.5 提交后工作树
- 已跟踪文件**全部 clean**（无遗漏门改、无缺失）。
- 剩余 218 个未跟踪根文档为目标**不纳入**的 C/D/E/REVIEW 类 + DQ csv，符合清单排除边界（后续如需可另行决策）。

## 4. 交付物
| 文件 | 说明 |
|---|---|
| `S1_INITIAL_COMMIT_MANIFEST.md` | 首次提交精确清单固化工程记录（已随 commit 1） |
| `S1_A4_2_INITIAL_GIT_COMMIT_REPORT.md` | 本报告（commit 2） |

## 5. 异常与未完成项
- **无异常**导致跳过安全校验或绕过边界；全程未 `git add .`/`-A`、未改 `.gitignore`、未动正式交付/归档/当前指针、未配置远程或推送。
- 已知说明（非缺陷）：
  - Windows `autocrlf` 在 `git add` 时产生 LF→CRLF 提示，属环境常规行为，不影响内容与语义。
  - 5 份驱动/测试的运行时路径改为 `Path.home()` 等价形式——在非原始用户名机器上该一次性历史驱动路径不再可解析（本机 `Path.home()==<HOME>`，行为一致）。这是“去个人路径保留语义”的固有取舍，已在清单/报告中明示。
  - 218 未跟踪根文档未纳入首提交，属任务授权范围之内的取舍（清单已冻结）。
- **未继续 S1-D / S1-C**（按要求在 A4-2 后停止）。
