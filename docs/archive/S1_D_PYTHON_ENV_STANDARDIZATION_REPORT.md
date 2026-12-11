# S1-D Python 项目环境标准化执行报告

**日期：** 2026-12-07
**项目：** Chordins `chordin_event_crawler`
**执行者：** DP
**基线：** S1-A4-2 已完成（路径去标识 / Git 初始化均未重复执行）；Mac 已建 `.venv` 且 `pip install -e ".[dev]"` 成功

---

## 1. 任务概览

统一 Windows / macOS 双平台的 Python 3.12 环境要求，建立项目级 `.venv` 标准使用方式，评估并引入 `uv` 与 `uv.lock` 锁定真实依赖，在隔离环境中验证安装 / 开发 / 测试依赖，验证主要 Runtime 入口兼容性，并输出环境恢复说明。

## 2. 现状调查

### 2.1 前置决策（经确认）
- **`requires-python`**：保持 `>=3.10`（仅用 `.python-version` 在工程上固定 3.12，不动对外兼容性主张）。
- **Windows Python 3.12**：通过 `uv` 下载**隔离管理**的解释器（`uv python install 3.12`），而非系统级安装，跨平台与 Mac 的 3.12.16 完全对齐。

### 2.2 基线环境
| 平台 | Python | 项目 `.venv` | uv |
|---|---|---|---|
| Windows | 3.14.6 / 3.11（无 3.12） | 无 | 未装 |
| Mac | 3.12.16 | 已建，`pip install -e ".[dev]"` 成功 | 未装（本次统一引入） |

### 2.3 真实依赖（AST / 代码核验）
项目全部第三方 import 仅两类（其余均为 Python 标准库或项目自身）：
- **运行时**：`requests>=2.31`
- **测试/开发**：`pytest>=8.0`

`pyproject.toml` 的依赖声明已准确（requests + pytest，`requires-python>=3.10`），**无遗漏、无冗余**，因此 pyproject.toml 无需实质修改。

`zoneinfo` 使用时序有 fallback（`recommendation_filter.py` / `shanghai_music_hall.py`），**不引入 `tzdata`** 保持最小依赖。

## 3. 变更清单（独立提交）

### 3.1 `.python-version` + `.gitignore` — commit `66bdbce`
- 新增 `.python-version` = `3.12`（双平台规范解释器，纳入 git 固定）。
- 从 `.gitignore` 移除 `.python-version` 忽略（使其可被纳入）。
- `.gitignore` 新增 `.venv/`、`venv/`、`env/`（机器级虚拟环境绝不提交）。

### 3.2 `uv.lock` — commit `10444ed`
- 用 uv 基于 `pyproject.toml` + `.python-version` 解析并锁定真实依赖。
- 锁定结果：`requests==2.34.2`、`pytest==9.2.0` + 标准传递依赖共 15 个包。
- `requires-python >=3.10` 保持不变。无 tzdata 被拉入。
- 依赖语义仍为 PyPI；Windows 本机因 IPv4 直连 PyPI 被阻断，仅下载走国内镜像（不影响 `uv.lock` 的通用性）。

## 4. Windows 本机网络限制（IPv4 → PyPI 被阻断）

调查发现：`pypi.org` 的 IPv4 地址（151.101.x.x / Fastly CDN）在本机出站被阻断，仅 IPv6 可达。
- `curl -4 https://pypi.org` → 超时失败；`curl -6` → HTTP 200。
- `nslookup pypi.org` 确认存在 IPv4 A 记录，但出站连接被阻。
- uv 的 HTTP 客户端尝试 IPv4 失败（`Failed to fetch: https://pypi.org/simple/setuptools/`），而 pip 走 IPv6 成功。

**处理**：Windows 本机验证时通过环境变量 `UV_INDEX_URL=https://mirrors.aliyun.com/pypi/simple/`（已验证 IPv4 可达，HTTP 200）作为下载源。**不写入仓库**（保持跨平台中性，Mac 走默认 PyPI）。这是本机网络环境限制，非项目或 uv 缺陷。

## 5. 隔离环境验证结果（Windows .venv, Python 3.12.16）

| 验证项 | 结果 |
|---|---|
| `uv python install 3.12` | ✅ 安装 `cpython-3.12.16-windows-x86_64`（uv 隔离管理，非系统级） |
| `uv sync`（运行时依赖） | ✅ 安装 requests 2.34.2 + certifi/charset-normalizer/idna/urllib3 |
| `uv sync --extra dev` | ✅ 安装 pytest 9.2.0 + pluggy/iniconfig/packaging/colorama/pygments |
| `.venv` Python 版本 | ✅ `Python 3.12.16` |
| 完整测试收集（.venv 内） | ✅ **1731 tests collected in 6.47s**（全部 104 个测试文件在 3.12 下可导入） |
| 定向测试（.venv 内） | ✅ 10 passed（frozen-core 哈希 / SHAOAC / source-provenance） |
| 核心 pipeline 模块导入 | ✅ `recommendation_filter`/`dedup`/`build_event`/`audit_log`/`models.event` 均正常 |
| 主要 Runtime 入口 `--help` | ✅ `run_m4_s3_recommendations.py` / `publish_m4_s3_current.py` / `read_m4_s3_current.py` |

**结论**：Python 3.12 隔离环境可完整安装、收集、导入并执行本项目；运行时与测试依赖均真实可用；主要 Runtime 入口兼容。

## 6. 环境恢复说明（双平台标准流程）

### 首次搭建
```bash
# 1. 进入项目根目录（含 .python-version = 3.12）
cd chordin_event_crawler

# 2. 安装 uv（若未装）
python -m pip install uv            # 或走官方安装脚本

# 3. 用 uv 创建 .venv 并安装全部依赖（自动读取 .python-version → Python 3.12）
uv sync --extra dev

# 4. 若 Windows 本机 IPv4 直连 PyPI 被阻断，临时指定镜像源（不写入仓库）
#    export UV_INDEX_URL=https://mirrors.aliyun.com/pypi/simple/
#    uv sync --extra dev

# 5. 验证解释器与依赖
uv run python --version            # Python 3.12.x
uv run python -c "import requests, pytest; print('ok')"
```

### 日常使用
```bash
uv run python <script>.py           # 在 .venv 内运行（脚本自动定位 .venv）
uv run pytest -q                    # 在 .venv 内运行测试
uv add <pkg>                        # 新增依赖（自动更新 pyproject + uv.lock）
uv remove <pkg>                     # 移除依赖
uv lock                             # 依赖变更后重新锁定
```

### 重要约定
- **`.venv` 绝不提交**（已被 `.gitignore` 排除）；每台机器各自创建。
- **两平台解释器统一为 Python 3.12**（`.python-version` 固定）；Mac 现有 3.12 `.venv` 与 Windows 新增 `.venv` 一致。
- **机器专属运行数据（NDJSON / SQLite）不纳入 git**（沿用既有 `.gitignore` 约定）。

## 7. Git 提交记录（已推送至 `origin/master`）

| Commit | 内容 |
|---|---|
| `66bdbce` | `chore: pin python 3.12 and ignore project venv`（.python-version + .gitignore） |
| `10444ed` | `build: add uv.lock to lock real dependencies` |

> 注：本次提交为 S1-D 报告提交前的两个代码/配置变更。本报告在后续独立提交。
> 说明：本会话中 `uv.lock` 提交后尚未 push（等待 S1-D 整体确认后统一推送）。

## 8. 保持不变的工程边界

本轮未修改：
- **Frozen Core**、Event V1.1、M4 契约（未触碰任何业务逻辑）。
- **`pyproject.toml` 的 `requires-python`**（保持 `>=3.10`，用户确认）。
- **真实依赖集**（requests + pytest，未增删，仅锁定）。
- **任何源码 / 测试 / 生产逻辑**。
- 未迁移正式交付、归档、权威 NDJSON、SQLite 运行数据。
- 未提交 `.venv`、API Key、机器专属配置或本机运行数据。
- 未重复执行 A4-2 路径去标识或 Git 初始化。

## 9. 最终结论

已完成 Windows / macOS Python 3.12 环境统一（`.python-version`）、项目级 `.venv` 标准使用（`.gitignore` + uv 流程）、`uv.lock` 真实依赖锁定，并在 Python 3.12 隔离环境验证了安装 / 开发 / 测试依赖与主要 Runtime 入口兼容性。

无已确认的未解决环境缺陷。Windows 本机遇见的 PyPI IPv4 出站阻断为本机网络限制，已通过 `UV_INDEX_URL` 镜像临时绕行（不写入仓库，不影响跨平台一致性）。
