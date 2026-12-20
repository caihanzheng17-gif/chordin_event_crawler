# macOS 首次克隆验证清单（Cross-platform Readiness）

> 本文档供将来在 macOS 上首次克隆本仓库时逐项验证，确认工程可跨平台工作。
> 标记约定：
> - ✅ **已在本机（Windows 2026-12-20）完成并验证**
> - 🔍 **静态检查通过，未在 macOS 实测**（需在 Mac 上确认）
> - ⚠️ **明确需在 Mac 上处理 / 已知差异**

## 0. 关键前提

- **GitHub 是本仓库跨设备的唯一可靠基线**。代码与文档从 `https://github.com/caihanzheng17-gif/chordin_event_crawler`（分支 `master`）克隆即得；**本地运行数据、数据库、凭据与必要配置不在代码仓库内**，需按下面的数据迁移一节单独处理。
- 仓库根 = 任意克隆位置；**无任何对 Windows 绝对路径的规范依赖**（见 `docs/architecture/CHORDINS_ENGINEERING_AND_REPO_CHARTER.md`，规范根已平台中立化）。

## 1. 克隆与环境

| 检查 | 状态 | 说明 |
|---|---|---|
| `git clone` + `git status --short --branch` 干净（HEAD==origin/master） | ✅ | 工作树只应显示「无改动」；`docs/verification/` 下 6 个 `.md` 为历史只读报告**故意未提交**，会显示为 untracked，属正常，勿误提交。 |
| `.python-version`（3.12）→ 用 `uv python` 安装匹配版本 | 🔍 | 需 macOS 网络。 |
| `uv sync --extra dev` | 🔍 | 见 ⚠️ uv.lock 镜像。 |
| `uv run pytest` 全量通过 | 🔍 | Windows 基线 = **2243 passed / 3 skipped**（3 skip 为 symlink 权限，非 macOS 问题）。Mac 上预期全部或几乎全部通过。 |

**⚠️ uv.lock 镜像（重点）**：当前 `uv.lock` 的 14 个包全部钉在 `https://mirrors.aliyun.com/pypi/simple/`。若 macOS 无法访问阿里镜像：
1. 在**有 pypi.org 网络的环境**重生成锁：`uv lock --index-url https://pypi.org/simple/`（或设 `UV_INDEX_URL=https://pypi.org/simple/` 后 `uv sync`）。
2. **不要**手工把 `uv.lock` 里的 `mirrors.aliyun.com` 换成 `pypi.org`——两者 URL 路径前缀不同（Aliyun 是 `/pypi/packages/...`，pypi.org 是 `/packages/...`），盲改会产生失效 URL。
3. 若 Mac 可访问阿里镜像，则当前锁即可直接 `uv sync`（锁内已含 macosx wheel，与系统无关）。

## 2. 代码 / 路径 / 大小写

| 检查 | 状态 | 说明 |
|---|---|---|
| 无 Windows 绝对路径 / 盘符 `/C:` 依赖 | ✅ | 全仓库扫描：仅历史归档与运行记录如实记录 Windows 路径（point-in-time），非依赖；`test_h1v1_program_cleanup_verification.py` 用 `Path.home()` + 文件存在守卫，缺失时 skip 而非 fail（正确可移植写法）。 |
| 文件系统大小写敏感性（macOS 默认大小写不敏感、APFS 可敏感） | 🔍 | 仓库内无明显同名不同大小写文件；测试 fixture 均按精确小写/字面名加载。 |
| 反斜杠 `\` / 分隔符 | ✅ | `pathlib` 全仓库使用，未用字符串拼路径。 |
| `.bat` / Windows 专用脚本 | ✅ | 无；操作脚本均为 `.py` + `argparse`，跨平台。 |

## 3. 运行数据、数据库、凭据与配置（数据迁移方案）

以下内容**不在代码仓库**（均被 `.gitignore` 排除），换 Mac 时需按数据迁移单独处理，**不要**把它们混进 git：

| 数据项 | 位置（Windows） | Mac 迁移说明 |
|---|---|---|
| 生产 M4 正式数据 / delivery runs | `M4_S3_RUNS/`、`M4_S3_CURRENT/current_run.json` | gitignored；**不在仓库**。换设备后由下一次正式发布重新生成；如需迁移既有指针，手动拷贝这些目录到 Mac 同相对路径。 |
| 运行时 SQLite / 隔离 run 产物 | `*.sqlite`、`_*_isolated/`、`_*_recon/` 等 | gitignored；多为可再生成 run 产物，无需迁移（重跑即得）。 |
| 证据库 | 仓库根 `evidence_claims.db`（gitignored） | 若需保留既有 Claim 历史，手动拷贝该 .db 文件（不可再生成时）。 |
| 凭据 / 签名 / 密码 | 无硬编码凭据在仓库 | 各来源签名门禁（njsjy jsartapi 等）不走凭据、为逆向受限；若未来引入凭据，一律放环境变量 / `.env`（gitignored），绝不入库。 |
| 时区 / 语言 | `TZ`/`PYTHONUTF8` | macOS 默认 UTF-8，无需 `PYTHONUTF8=1`；项目在 `CITY_TZ` 内自管城市时区，与系统时区无关。 |

> **原则**：代码与文档 = GitHub 恢复；运行数据 / DB / 凭据 / 配置 = 明确的数据迁移方案（上表），**永远不混入代码仓库**。

## 4. 编码 / 日期 / 时区

| 检查 | 状态 | 说明 |
|---|---|---|
| UTF-8 | ✅ | 全仓库 UTF-8；macOS 默认 UTF-8，无 GBK 控制台问题（Windows 下消费脚本才需 `PYTHONUTF8=1`）。 |
| 日期 / 时区 | ✅ | 生产系统以 `CITY_TZ` 城市时区自管，与主机 OS 无关；archival 存 UTC（见 memory「时区显示约定」）。 |
| 非 ASCII 文件名 fixture | 🔍 | `volchok / podachev / vienna_frühling` 等被测试按精确字面名引用；macOS 文件系统可正常承载与读取。 |

## 5. 产出：换 Mac 后建议的首日动作（按序）

1. `git clone` + 核对 HEAD==origin/master、`git status` 干净。
2. `uv sync --extra dev`（遇到镜像问题按 §1 重钉 pypi.org）。
3. `uv run pytest` —— 应在 **2243 passed / 3 skipped** 附近（skip 数不同不叫失败）。
4. 读 `docs/README.md`（当前生产指针 `20261220-083045-579264`、29 源、按城索引）定位每一功能为什么存在。
5. 需要正式数据/证据时按 §3 手动迁移目录（git 无这些文件）。
6. 更新本清单，把 🔍 逐项标记为 ✅ 以完善跨平台记录。

---
*状态：✅ 项已在 Windows（2026-12-20）完成验证；🔍/⚠️ 项为静态判断，需在 macOS 首次克隆时实测确认。本仓库从未在 macOS 上运行，未声称 macOS 实测通过。*
