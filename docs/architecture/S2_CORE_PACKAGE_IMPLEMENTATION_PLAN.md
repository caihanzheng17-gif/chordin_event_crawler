# Chordins S2 — 统一 Core Package 化实施方案（已修订，Option B 已实施）

> 状态：**已修订并实施**。本文档原为"只设计"稿（§2.1 曾推荐选项 A：保留扁平命名空间）。
> 依产品负责人决策，**放弃选项 A，采用选项 B——真正的统一 `chordins_core.*` 命名空间**：
> 将 `models/ pipeline/ sources/ fixtures/` 迁移入单一 `chordins_core/` 包，全部内部 import
> 改写为 `chordins_core.*` 前缀，不保留扁平顶层 import 作为长期兼容。
> 目标：发行名 `chordins-core`，setuptools + `pyproject.toml`；保留既有业务行为、
> Frozen Core（仅允许 import 路径迁移）、Event V1.1、推荐规则与 M4 正式交付契约。

---

## 0. 复用的既有材料（不重跑审计）

本方案**直接复用** S0/S1 结论与既有 S2 设计稿，未重复执行全仓库盘点/统计：

| 复用项 | 出处 | 用在本方案的哪里 |
|---|---|---|
| 工程结构 / 数据空间盘点 | `S0_ENGINEERING_STRUCTURE_AND_DATA_SPACE_INVENTORY.md` | 迁移前布局依据（仓库根=运行时根，代码嵌套于 `chordin_event_crawler/chordin_event_crawler/`） |
| 工程资产 / Agent 环境索引 | `S1_ENGINEERING_ASSET_AND_AGENT_ENVIRONMENT_INVENTORY.md` | `_CODE_ROOT` / `ROOT=parents[N]` 两套根解析约定 |
| 首次提交清单 + 排除边界 | `S1_A3_INITIAL_COMMIT_MANIFEST_AND_SECURITY_REVIEW.md` | 迁移不得触碰正式交付/NDJSON/SQLite/Agent 凭据边界 |
| `.gitignore` 规则 | `S1_A2_GITIGNORE_RULE_DESIGN_AND_VALIDATION.md` | 迁移后忽略语义平移保持 |
| 冻结决策/契约 | A/B 类冻结记录 | 迁移不动这些；仅移动路径不改内容 |

---

## 1. 现状核验结论（S2 首次定点核验，与旧稿一致）

1. **仓库根 = 运行时 sys.path 根**：代码包被嵌在第二层同名嵌套目录 `chordin_event_crawler/chordin_event_crawler/`（无 `__init__.py`，作路径根用）。
2. **全部内部 import 为"扁平式"**：`from models.x / from pipeline.x / from sources.x`，全仓库 **0 处** `chordin_event_crawler.` 前缀。
3. **脚本/驱动引导方式**：`scripts/*.py` 计算 `_CODE_ROOT = <repo>/chordin_event_crawler`（或 `ROOT=parents[N]`）后 `sys.path.insert`，再扁平 import。根驱动（`m6_*.py`/`m7_*.py`/`verify_*.py`）与旧根 `m4_s5_s1_root_sIVxcE/publish_driver.py` 依赖此层级。
4. **依赖方向（无环）**：`sources→pipeline→models`；`models` 叶子（不 import 下层）；`pipeline` 从不 import `sources`；`fixtures` 仅被 `tests` 引用。
5. **当前无打包元数据**（根）；嵌套目录内有一份旧 `pyproject.toml`（发行名 `chordin-event-crawler`）、`requirements.txt`。
6. **模块规模**：`sources/` 24、`pipeline/` 28+`__init__`、`models/` 3、`scripts/` 63、`tests/` 104、根驱动 6。

---

## 2. 最终目标 Package 目录结构（`chordins-core` / 已达成）

```
chordin_event_crawler/            (仓库根，不变；M4_S3_*、证据、scripts/ 均原地)
├── chordins_core/                ☆ 新的统一命名空间包
│   ├── __init__.py               ☆ 新增——版本标识 + 公开面（不承载逻辑，不跨层 import）
│   ├── models/                   (ev event.py, raw_candidate.py)
│   ├── pipeline/                 (28 模块)
│   ├── sources/                  (24 模块)
│   └── fixtures/                 (测试/离线样本，保留在仓库供测试/离线，不入 wheel)
├── tests/                        (现 tests/，104，仓库根，不入发行包)
├── scripts/                      (现 scripts/，63，仓库根，原地)
├── *.py 根驱动                    (m6_*.py / m7_*.py / verify_*.py，原地)
├── pyproject.toml                ☆ 新增（发行名 chordins-core）
├── README.md / SOURCE_TRUST_MATRIX.md / requirements.txt   (由嵌套目录迁至仓库根)
└── (M4_S3_RUNS / M4_S3_CURRENT / 证据 / .m* 目录 全保持原地)
```

> 旧嵌套目录 `chordin_event_crawler/chordin_event_crawler/` 仅剩历史报告（V1.4/V12）与诊断残留，不承载代码。

---

## 3. 实施决策（替代旧稿 §2 的选项 A）

| 决策项 | 结论 |
|---|---|
| 命名空间 | **`chordins_core.*` 全前缀**，不保留扁平顶层 import（Option B） |
| 打包工具/发行名 | setuptools + `pyproject.toml`，发行名 **`chordins-core`**，包导入名 `chordins_core` |
| fixtures | **最终实现**：保留在仓库 `chordins_core/fixtures/` 供测试/离线运行，**不随正式 wheel 分发**（`packages.find exclude=["chordins_core.fixtures", ...]`）。~~原方案经 `[tool.setuptools.package-data]` `"chordins_core.fixtures"=["**/*"]` 随发行包分发，已在 S2 closeout 修正~~ |
| tests | 保留在仓库根 `tests/`，不纳入发行包（`packages.find include=["chordins_core*"]`） |
| 旧根 `m4_s5_s1_root_sIVxcE` & 根驱动 | 保留原地（存量诊断入口），仅保证 import 可解析；不迁回 Package |
| Python 版本 | 不升级，`requires-python >=3.10`（与现有环境一致） |
| 依赖 | 不升级/不加无关依赖；运行时 `requests>=2.31`、dev `pytest>=8.0` 不变 |

---

## 4. import 与路径迁移策略（实际执行）

### 4.1 import 改写（机械，607 处 / 232 文件）
对 `chordins_core/ tests/ scripts/ m6_*.py m7_*.py verify_*.py m4_s5_s1_root_sIVxcE/publish_driver.py` 中的 `.py` 文件做**仅 import 行**的文本改写：

| 原 | 新 |
|---|---|
| `from models.x import ...` | `from chordins_core.models.x import ...` |
| `from pipeline.x import ...` / `from pipeline import x` | `from chordins_core.pipeline.x import ...` |
| `from sources.x import ...` | `from chordins_core.sources.x import ...` |
| `from fixtures.x import ...` | `from chordins_core.fixtures.x import ...` |
| `import pipeline.x` / `import sources.x` | `import chordins_core.pipeline.x` / `...sources.x` |

机器不可识别的字符串型引用（`monkeypatch.setattr("sources.xinghai.fetch_detail",...)`、子进程 bootstrap `"from pipeline import ..."`）逐处同步改写。**不改任何业务语句、断言、推荐规则、测试语义。**

### 4.2 脚本/驱动路径解析（`scripts/`、根驱动、旧根驱动）
- `run_*.py` / smoke：`_CODE_ROOT` 由 `<repo>/chordin_event_crawler`（嵌套路径根）改为 **`<repo>`（仓库根）**（`os.path.join(dirname,"..")`），使 `chordins_core` 可解析；离线 `Path(_CODE_ROOT)/"fixtures"` → `Path(_CODE_ROOT)/"chordins_core"/"fixtures"`。
- M4 体系脚本：`PKG = ROOT / "chordin_event_crawler"` → `PKG = ROOT`（仓库根）。
- `_PKG_ROOT`/`_REPO_ROOT`/`_PKGROOT`：指向仓库根。
- 根驱动/旧根驱动：仅 import `publish_m4_s3_current`（该模块注入仓库根），其内 `Path.home()/.../chordin_event_crawler/...` 物理路径（仓库目录名未变）仍有效，无需改。

### 4.3 测试路径（`tests/` 自嵌套迁至仓库根，深度减一）
- 绝大数 `FIXTURE_DIR = os.path.join(dirname,"..","fixtures",...)` 变更为 `.../ "..", "chordins_core", "fixtures", ...`。
- 父级路径基（`ROOT/_ROOT/_PKG_ROOT/_REPO` 及 `parents[N]`）按"文件上移一层"统一修正（`parents[2]→parents[1]`、`parent.parent.parent→parent.parent`、`.resolve().parents[2]→parents[1]`），使 `ROOT`/scripts/数据路径仍指向仓库根正确物理位置。
- 测试内 `chordins_core/fixtures/...` 访问一致；`tmp_path / "fixtures"`（pytest 临时目录）保持不变。

### 4.4 开发/安装导入方式
- 开发期：`pip install -e .` 使 `chordins_core` 全局可导入；同时 `scripts`/驱动保留 `_CODE_ROOT`=仓库根的 sys.path 注入（路径根方式），双保险。
- `from chordins_core.models.event import Event`、`from chordins_core.pipeline.classify import classify`、`from chordins_core.sources.szyyt import ...`、`from chordins_core.fixtures.synthetic_cases import ...` 均验证可导入。

---

## 5. Package 配置（新 root `pyproject.toml`，最终实现）

```toml
[build-system]
requires = ["setuptools>=61"]
build-backend = "setuptools.build_meta"

[project]
name = "chordins-core"
version = "0.1.0"
requires-python = ">=3.10"
dependencies = ["requests>=2.31"]

[tool.setuptools.packages.find]
include = ["chordins_core", "chordins_core.models", "chordins_core.pipeline", "chordins_core.sources"]
exclude = ["chordins_core.fixtures", "chordins_core.fixtures.*"]
[tool.pytest.ini_options]
testpaths = ["tests"]
```

> **closeout 修正**：初始方案曾带 `[tool.setuptools] include-package-data = true` 与
> `[tool.setuptools.package-data] "chordins_core.fixtures"=["**/*"]`，使 fixtures 随发行包分发。
> 因 S2 closeout 调整 fixtures 发行边界，最终 `pyproject.toml` 通过 `packages.find` 的
> `exclude = ["chordins_core.fixtures", "chordins_core.fixtures.*"]` 将 fixtures **排除在正式 wheel 之外**；
> fixtures 仍保留在仓库 `chordins_core/fixtures/`，供仓库内测试与离线运行从仓库文件系统解析。
> 初始配置块已删除，以上为最终事实配置。

- `pip install -e .` → **成功**（生成 `chordins_core-0.1.0-0.editable` wheel）。
- 正式 wheel 内容核验：`chordins_core-0.1.0-py3-none-any.whl` = 248 KB / 61 文件 / **0 fixtures**（仅 models/pipeline/sources + dist-info）。
- 旧嵌套 `pyproject.toml`（发行名 `chordin-event-crawler`）已 `git rm`（被根 pyproject 取代）。

---

## 6. 迁移顺序与验收（已按 §6 执行）

1. **基线打点**：迁移前 pytest `1725 passed / 3 failed / 3 skipped`；当前指针 `20261205-000236-656409`；Frozen Core 7 文件 git blob hash 记录。
2. **包根形式化**：`git mv` 迁 `models/pipeline/sources/fixtures` → `chordins_core/`，`tests/` → 仓库根 `tests/`。
3. **入口路径更新**：改 `scripts`/根驱动/旧根驱动的 sys.path 与 fixture 路径（见 §4.2）。
4. **扁平可解析验证**：全量 pytest 零断言改动通过（见 §7 A2）。
5. **打包配置**：写 root `pyproject.toml`，`pip install -e .` 成功，`import chordins_core[.models|.pipeline|.sources|.fixtures]` 通过。
6. **回归与冻结校验**：Frozen Core/Event V1.1/推荐规则/M4 读取路径全绿；数据/指针未触碰（见 §7）。

**验收标准对照**
- **A1 导入可解析**：`chordins_core.__version__` 可读；`import chordins_core; chordins_core.models...` 全通过。✅
- **A2 全量测试**：迁移后 `1725 passed / 3 failed / 3 skipped`，与基线**逐项一致**（3 failed 为既有 `frozen_publisher`/`prepare_shoac` 数据窗/`ncpa source_url` 三项，非迁移引入）。✅
- **A3 运行入口等价**：`read_m4_s3_current.py` 输出与 manifest 一致（107 行/on_sale 17/issues 0）；`run_anticket.py`/`szso_smoke.py` 离线运行 exit 0 且 fixture 路径正确解析。✅
- **A4 冻结契约不变**：Frozen Core 7 文件除 **1 条 import 路径**外字节不变（`models/event.py` 字节级 0 改动，blob hash 不变）；Event V1.1、推荐规则、M4 交付契约测试全绿；`current_run.json`/归档 **0 字节改动**。✅
- **A5 排除边界**：M4_S3_*、NDJSON、SQLite、Agent 凭据不入版本库；`git status` 仅预期迁移文件。✅
- **A6 无重复/无遗漏**：`chordins_core/` 文件计数与迁移前 `models+pipeline+sources+fixtures` 一致（无残留孤立代码模块）。✅

---

## 7. 尚存事项 / 开放项（供后续决定）

| 项 | 说明 |
|---|---|
| 备份文件 `sources/szyyt.py.h1c1_backup_pre_fix`等 | 非 `.py` 扩展名、历史快照，仍含扁平 import 但不参与导入/打包/测试；如要彻底去除旧式残留可在后续单独处理（不影响当前可解析性）。 |
| 根驱动绝对路径 `Path.home()/Documents/Chordins/chordin_event_crawler/...` | 历史一次性驱动；仓库目录名未变则物理路径仍有效。跨设备迁移时这些硬编码待另立轻重（属旧架构遗留，非本次引入）。 |
| M4 只读 `read_m4_s3_current.py` 控制台 GBK 编码 | 打印 `•` 时 Windows GBK 控制台抛 `UnicodeEncodeError`（非逻辑错误，`PYTHONIOENCODING=utf-8` 下正常输出）。属既有环境行为，非 Package 化引入。 |
| 迁移辅助脚本 `_s2_import_normalize.py` / `_s2_path_rewrite.py` / `_s2_test_path_normalize.py` | 一次性迁移工具，**已在 S2 closeout 删除**（确认无任何代码引用后清理），不再留在工作区，不纳入版本库。 |

---

## A. 定点核验清单（本次 S2 迁移实际执行/核验项）

- import 全改写未动业务断言：全量 pytest 与基线逐项一致（A2）。
- Frozen Core 内容一致性：`git diff` 逐文件核验，仅 import 路径行变化（A4）。
- M4 指针与数据未被触碰：`current_run.json` 内容未变；`git status` 无 M4/证据条目（A5）。
- 无意外旧式扁平导入：`grep` 扫描，可执行 `.py` 与字符串型引用 0 残留（仅历史备份/docstring 例外，见 §7）。

---
*本文件为 S2 修订+实施记录。迁移已完成，符合"最小必要改动、不顺手重构、不升级 Python、不改 Frozen Core 内容（除路径）、不改业务语义"约束。*
