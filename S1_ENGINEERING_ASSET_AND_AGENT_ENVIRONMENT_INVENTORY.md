# Chordins S1-B + S1-E — 工程资产与 Agent 开发环境只读盘点

> 状态：只读盘点（S1-B + S1-E），未做任何修改、迁移、安装或重构。允许的唯一写入 = 本报告文件。
> 对象：`<HOME>\Documents\Chordins\chordin_event_crawler\` + 用户级 Agent 环境（`.codex`、`.claude`、`.claude-code-router`、快捷命令链）。
> 前置：基于 `S0_ENGINEERING_STRUCTURE_AND_DATA_SPACE_INVENTORY.md`，重点补充"工程资产/历史交付依赖 + Agent 开发环境恢复"。
> 结论标注：**[事实]**=已核实；**[判断]**=基于证据的判断；**[未核]**=尚未核实；**[建议]**=建议方案。
> ⚠️ 未输出任何密钥值。凭据仅以"字段名 + 是否存在"记录。

---

## 1. Executive Summary

Chordins 的现状是**源码 + 历史交付 + 工程知识三者分属三个独立空间**，且分别存在不同的迁移风险：

1. **源码**（~17.5M）逻辑自洽、无内置凭据、可整体进 Git，是三个空间中**迁移风险最低**的；但被**5 个根级驱动脚本的硬编码 C 盘绝对路径**拖累（其中 3 个必须先解除路径依赖才能跨设备跑）。
2. **历史交付/生产数据**（`M4_S3_RUNS` 4 个 + 陈旧根 8 个）**分裂在两个项目根**，`m4_s5_s1_root_sIVxcE` 仍被 `prepare_shoac_publish.py` 硬编码读取——**双根在归一前不可整体清除**。
3. **工程知识**（140+ 条 Claude Code memory + 203M 会话记录 + 307 份根级报告）**几乎全部在个人环境里、不在仓库内**——这是跨设备恢复时**最容易丢失**的资产，但也是**最容易按类别选择性归档**进仓库的。

Agent 环境四组件（Codex / Claude Code / CCR / DP-Qwen 快捷命令）中，凭据集中在 CCR 的 provider 配置与 Codex 的鉴权文件中；**恢复顺序 = 先恢复凭据边界（重新授权）→ 再恢复可移植配置 → 最后恢复数据/知识**。详见各节。

---

## 2. Project and Production Asset Inventory（S1-B）

> 本仓库无 git、无 `.gitignore` [事实]；`git -C . rev-parse --is-inside-work-tree` → fatal：not a git repository [事实]。

### 2.1 主仓库与第二层源码目录的实际边界

| 路径 | 角色 | 大小 |
|---|---|---|
| `chordin_event_crawler/`（仓库根）| 报告 + 数据 + 一次性驱动 | 67M 总 |
| `chordin_event_crawler/chordin_event_crawler/`（**第二层嵌套**包）| 真正可导入源码：`pipeline/`(30 模块)、`sources/`(24 适配器)、`models/`、`fixtures/`、`tests/`(104)| 16M |
| `chordin_event_crawler/scripts/` | 运行入口：run_*/publish/read/render/管理 + smoke | 1.5M |
| `chordin_event_crawler/*.md` | 307 份报告平铺在根 | — |

[事实，S0 核实一致]

### 2.2 两套 M4 正式交付根及全部 delivery_id

| 根 | delivery_id 全集 | 当前指针 |
|---|---|---|
| **主根** `M4_S3_RUNS/` | `20261201-201121-900717`、`20261204-161151-474484`、`20261204-233607-566610`、`20261205-000236-656409` | `M4_S3_CURRENT/current_run.json` → `20261205-000236-656409` |
| **陈旧根** `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/` | `20261117-203108-778093`、`20261122-174659-609617`、`20261122-200653-154955`、`20261123-222705-125912`、`20261123-225315-700822`、`20261124-113544-948074`、`20261127-105809-426468`、`20261127-231338-240598` | 其下 `M4_S3_CURRENT/current_run.json` → `20261127-231338-240598` |
| **渲染层** `M4_S5_S2_rendered/` | `20261117-203108-778093`、`20261122-200653-154955`（`recommendations.md`）| 不持有指针 |

[事实] 主根 4 个 + 陈旧根 8 个 = 12 个正式交付，历史**切成两段**。

### 2.3 `current_run.json` 指针与历史归档关系

- 指针为相对路径（`M4_S3_RUNS/<id>/...`），只相对"发布它的根"解析 [事实]。
- 每个 delivery 目录含：`m4_s3_recommendations.csv`（19 列契约）+ `m4_s3_manifest.json`（rebuild/status counts/cross_source_fid_groups）+ `inputs/*.ndjson`（证据**拷贝快照**）[事实]。
- **manifest 的 `inputs[].path` 指向的是 task 工作目录的"原始"NDJSON**（如 `._m7_bj_status_transition_run_final\...ndjson`，带反斜杠），delivery 内的 `inputs/` 是副本——**拷贝 delivery 并不能在新机定位原始证据** [事实]。

### 2.4 历史交付依赖的原始 NDJSON / SQLite / Fixture / 证据

- **NDJSON**：199 个，分散在 `M4_S3_RUNS/<id>/inputs/` + 79 个 task 目录；NDJSON 是**唯一不可重建的权威事件证据**（`sqlite_store.py` docstring）[事实]。
- **SQLite**：53 个，全在 task 目录（`.m7_*_run_*/*.sqlite`、`*.db`），是**可重算投影** [事实]。
- **Fixtures**：`chordin_event_crawler/fixtures/`（30 项，含 cross_source_gz、各源离线样本）；`synthetic_cases.py`。是测试基准，**应收录进源码 git** [事实]。
- **HTML 证据**：task 目录内大量页面快照（如 `._m7_bj_approval_review/*.html`、`.m7_szdjy_real_run_20261203/*.html`），源端可能已变，**不可再采，须独立备份** [判断]。

### 2.5 仍被脚本硬编码引用的历史目录（S1-B 重点）

经全仓库 grep，**5 个 `.py` 硬编码了 `<HOME>\...` 绝对路径** [事实]：

| 文件 | 硬编码引用 |
|---|---|
| `m6_ncpa_publish_driver.py` | `sys.path` 注 `...\scripts`；`FORMAL = ...\m4_s5_s1_root_sIVxcE`；`NCPA = ...\.m6_ncpa_real_run_20261123_212322\audit\NCPA-....ndjson` |
| `m6_ncpa_source_url_fix_driver.py` | `FORMAL = ...\m4_s5_s1_root_sIVxcE`；`WORK = ...\chordin_event_crawler` |
| `m7_bmh_redelivery_driver.py` | `ROOT = ...\chordin_event_crawler`；`RECAP = ...\._m7_bmh_recapture_prep\recapture_audit\....ndjson`；读 `M4_S3_RUNS/20261204-161151-474484/m4_s3_manifest.json` |
| `m4_s5_s1_root_sIVxcE/publish_driver.py` | `sys.path` 注 `...\scripts`；`ISOLATED`、`IN` 均绝对 |
| `chordin_event_crawler/tests/test_h1v1_program_cleanup_verification.py` | `_RUNDIR = <HOME>/.../.phase2_s6_run_20261107T192809`（测试 fixture）|

**关键对比**：最新的 `m7_bj_status_transition_driver.py` 已改用可移植的 `ROOT = Path(__file__).resolve().parent` — 说明**可移植写法已被采纳，旧驱动是遗留欠账** [判断]。

### 2.6 `prepare_shoac_publish.py` 的旧历史依赖

`scripts/prepare_shoac_publish.py` 硬编码两个历史 task 目录 [事实]：
- `ROOT / ".m7_shoac_real_run_20261126_1346" / "audit"`（line 78）+ README 引用 `.m7_shoac_real_run_20261126_1346/audit/SHOAC-<run_id>.ndjson`
- `ROOT / "m4_s5_s1_root_sIVxcE" ... "M4_S3_RUNS" / "20261124-113544-948074"`（line 83-85, 280）
- WORK 默认 `ROOT / ".m7_shoac_integrate_run_<ts>"`（line 88）
→ **`m4_s5_s1_root_sIVxcE` 是活动依赖，非死副本**。迁移前必须解除此引用才能安全处置双根。

### 2.7 其他旧路径 / 绝对路径 / C 盘 / 跨目录依赖（完整清单）

- 环境变量：全仓库仅 1 处 `os.environ`（在 `tests/test_v17_candidate_export_cli.py:513`，测试子进程）[事实]；**无任何 `os.getenv`/`expanduser`**。
- `run_source_tracker.py:91` 默认 `--store .source_tracker.sqlite`（**CWD 相对可写默认**）[事实]。
- `run_m4_s3_recommendations.py:181-184` / `run_m4_s2_read_path.py:107` 无 `--input` 时回退历史 `.phase2_s3_run_20261106T193911`、`.phase2_s6_run_20261107T192809` [事实]。
- `leyou_shanghai_fetch.py:32-34,62` 默认 `--outdir` 写进 `chordin_event_crawler/fixtures/leyou_shanghai/`（**运行产物写入只读测试空间**）[事实]。
- 跨目录依赖：指针对 `M4_S3_RUNS` 的相对路径、manifest 对 task 目录的绝对/相对引用、两个驱动对 `m4_s5_s1_root_sIVxcE` 的绝对引用 [事实]。

### 2.8 Git 收录 / 排除 / 独立备份建议（详见 §10）

- **进 Git**：`chordin_event_crawler/`（源码+fixtures+tests+pyproject/requirements）、`scripts/`、根级报告 `*.md`。
- **排除（gitignore）**：`M4_S3_RUNS`、`M4_S3_CURRENT`、`M4_S5_S2_rendered`、`M4_S2/M4_S3_validation_output`、全部 `.m*_*/._m*_*` task 目录、`m4_s5_s1_root_sIVxcE`、`__pycache__`、`.pytest_cache`、`*.sqlite`、`*.ndjson`（数据）。
- **独立备份**：历史交付证据 NDJSON/SQLite/HTML（§2.4）、`m4_s5_s1_root_sIVxcE` 11 月段。

---

## 3. Codex Environment Inventory（S1-B / S1-E）

> 本小节由我直接只读核实（原委托子代理超时未返，改由主流程代查）。位置 `<HOME>\.codex`。

### 3.1 结构概览

| 项 | 角色 | 类别 | 备注 |
|---|---|---|---|
| `.codex/config.toml`（5KB）| 主配置 | AGENT_CONFIGURATION | OpenAI Codex app 主配置，见下 |
| `.codex/auth.json`（4KB）+ `auth.lock` | **凭据：ChatGPT OAuth 登录态**（`preferred_auth_method=chatgpt`）| SECRET_OR_CREDENTIAL | **不读取值**；字段名记录 |
| `.codex/AGENTS.md` | 全局指令文件 | AGENT_EXTENSION | **当前为空（0 字节）** [事实] |
| `.codex/deepseek.config.toml` | DP 模型覆盖 | AGENT_CONFIGURATION | `model=DeepSeek-V4-Flash-0731-W8A8`, `model_provider=deepseek` |
| `.codex/qwen.config.toml` | Qwen 模型覆盖 | AGENT_CONFIGURATION | `model=Qwen3.5-122B-A10B`, `model_provider=aigw.dlut.edu`, `base_url=http://127.0.0.1:4444/v1`, `env_key=AIGW_DLUT_EDU_API_KEY`（字段名）|
| `.codex/backup-before-gpt-default-20260903-191009.toml` | 历史配置备份 | RUNTIME/DATA | 含 `[model_providers.deepseek]` `base_url=https://api.deepseek.com/` |
| `.codex/.codex-global-state.json`/`.sqlite` + `.tmp-*` | 全局状态存储 | RUNTIME_DATA | 可重建 |
| `.codex/.chatgpt-projects/`、`archived_sessions/`、`attachments/`、`app-server-daemon/`、`.sandbox*` | 会话/运行 | AGENT_SESSION / RUNTIME | 会话历史 |
| `.codex/logs`、`plugins/cache`、`.cache` | 缓存/插件 | REBUILDABLE_CACHE | 可重建 |

### 3.2 `config.toml` 要点（红敏后）

- `model="gpt-5.6-luna"`、`model_provider="openai"`、`preferred_auth_method="chatgpt"`、`approval_policy="never"`、`sandbox_mode="danger-full-access"`、`windows.sandbox="elevated"` [事实]。
- **插件很多**：openai-primary-runtime（documents/spreadsheets/presentations/pdf/template-creator）、openai-bundled（visualize/browser/computer-use/codex-app-tools）、google-calendar、slack [事实]。
- **MCP server**：`[mcp_servers.node_repl]`（`node_repl.exe`，env_vars 若干）[事实]。
- **硬编码大量 C 盘绝对路径**：`<PROGRAMFILES>\WindowsApps\OpenAI.Codex_26.1123.13983.0_x64__2p2nqsd0c76g0\...`（codex.exe、node.exe、node_repl.exe、notify 命令、NODE_REPL_*、CODEX_HOME=...\.codex）——**特异于 Codex App 版本号与安装位置，迁移必须重装同/兼容版本并改写** [事实]。
- **trusted 项目列表含 `...\documents\chordins`** → 本地证明 Codex 曾用于 Chordins [事实]。

### 3.3 凭据边界（字段名，不取值）

- `auth.json`：ChatGPT OAuth 登录态（`preferred_auth_method="chatgpt"` / `forced_login_method="chatgpt"`）→ **真值不可备份明文，新设备重新 `codex login`** [判断]。
- `qwen.config.toml`：`env_key="AIGW_DLUT_EDU_API_KEY"`（**环境变量名**，指向 dlut 网关的 DeepSeek/Qwen key）→ 新设备重设该环境变量 [事实]。
- `deepseek` provider 现未在 `config.toml` 激活（备份 toml 里有 `api.deepseek.com`），若复用 DeepSeek 官方需自行配置 [事实]。

---

## 4. Claude Code Environment Inventory（S1-E）

> 本小节由我直接只读核实。

### 4.1 目录与大小

`<HOME>\.claude`（243M）[事实]。结构：

| 子项 | 角色 | 类别 | 可重建 |
|---|---|---|---|
| `.claude/settings.json` | 全局配置：`permissions.defaultMode=dontAsk`、`model`、`editorMode`、`language=Chinese`、`autoMode.environment`(24项)、`crossSessionInbound=accept` **[事实]** | AGENT_CONFIGURATION | 否 |
| `.claude/settings.local.json` | `permissions.allow` 工具放行白名单 **[事实]** | AGENT_CONFIGURATION | 否 |
| `.claude.json`（家目录）| `userID`/`machineID`/`installMethod=global`/`projects` 作用域（仅 `<HOME>` + `<HOME>/VibeCoding`）/mcpServers **均空** **[事实]** | AGENT_CONFIGURATION | 身份字段需保留/重建 |
| `.claude/projects/C--Users-<HOME>/memory/` | **140+ 条持久记忆，几乎全部 Chordins 工程知识**（M4/M6/M7/m7-szyyt 等，756K）见 §7 **[事实]** | PROJECT_KNOWLEDGE | 否（须备份/归档）|
| `.claude/projects/C--Users-<HOME>/*.jsonl` | 130+ 会话记录（203M 总），含完整对话 **[事实]** | AGENT_SESSION | 否（可选择性归档）|
| `.claude/history.jsonl` (672K) | 命令历史 | RUNTIME/CACHE | 可重建 |
| `.claude/plugins/marketplaces/claude-plugins-official/` | 官方插件市场 | AGENT_EXTENSION | 可重拉 |
| `.claude/backups/` | **空（count 0）** [事实] | — | — |
| `.claude/cache` / `daemon` / `telemetry` / `shell-snapshots` / `paste-cache` / `jobs` / `file-history` / `sessions` / `stats-cache.json` | 运行时/缓存/历史快照 | REBUILDABLE_CACHE | 大多可重建 |

### 4.2 全局 vs 项目级配置

- 全局：`.claude/settings.json`、`settings.local.json`、`.claude.json`（用户级）[事实]。
- **项目级：Chordins 仓库内没有任何 `.claude*`、`CLAUDE.md`、`AGENTS.md`、`.mdc`** [事实，find 为空]。→ 所有 Chordins 项目指令/知识都在**用户级 memory**，不在仓库。
- `VibeCoding`（另一个项目作用域 `<HOME>/VibeCoding`）有自己的 `CLAUDE.md`/`WORKFLOW.md`/`AI-Tools`，**与 Chordins 无关** [事实]。
- MCP：`.claude.json` 两作用域 `mcpServers`/`mcpContextUris` **均为空** → **无 MCP 扩展** [事实]。

### 4.3 Chordins 专属内容

- **核心 = `memory/` 目录**：是 Claude Code 持久记忆，按 m4/m6/m7 等命名，记录每个任务结论（我当前对话即依赖此记忆）。**这是高度 Chordins 专属、不可重建、目前仅在个人环境** [事实]。

---

## 5. Claude Code Router Inventory（S1-E）

> 本小节由我直接只读核实（原委托子代理超时未返）。位置 `<HOME>\.claude-code-router`。

### 5.1 安装 / 版本 / 启动

- **npm 全局安装**：`@musistudio/claude-code-router@1.0.73`（`package.json` 确认，bin=`ccr` → `dist/cli.js`）[事实]。
- `ccr` shim：`<HOME>\AppData\Roaming\npm\ccr` / `ccr.cmd` / `ccr.ps1`（PATH 上）[事实]。
- 配置目录 `~/.claude-code-router/`：`config.json`（335B）+ `config.qwen-backup.json` + `.claude-code-router.pid` + `plugins/`（空）+ `logs/` **[事实]**。
- **大小 1.4G 全在 `logs/`**（其中 `ccr-20261204120342.log` 单文件 480MB）——**纯日志，可删/可重建；配置本身仅 7KB** [事实]。
- 进程管理：`.claude-code-router.pid`（PID 文件）[事实]。

### 5.2 provider/模型路由配置（红敏后）

`config.json` 结构 **[事实]**：
- 顶层 `APIKEY = "local-secret-123"`（**占位/本地 dummy 值，非真凭据**）[判断]。
- `Providers[0]`：`name="dlut"`，`api_base_url="http://aigw.dlut.edu.cn/v1/chat/completions"`（大连理工 AI 网关，OpenAI 兼容），`api_key="***已脱敏***"`，`models=["Qwen3.5-122B-A10B","DeepSeek-V4-Flash-0731-W8A8"]`。
- `Router.default="dlut,DeepSeek-V4-Flash-0731-W8A8"`。
- `config.qwen-backup.json` 与 `config.json` **仅 `Router.default` 不同**（默认 Qwen 而非 DeepSeek）→ **DP/Qwen 由 Router 默认模型切换**。

配置引用：**单一 `config.json`，无跨文件引用**；`qwen-backup` 是手动备份副本 [事实]。

### 5.3 C 盘路径依赖与凭据

- `config.json` **无 C 盘绝对路径依赖**（provider 是 http URL）[事实]。
- 凭据字段：`api_key`（dlut，值已脱敏）→ **恢复时重新录入**，不备份明文 [判断]。
- 端口：CCR 作为本地路由器拦截 Claude 请求（与 Codex 侧 `127.0.0.1:4444` 对应，见 §3/§6）[推断]。

### 5.4 恢复所需

1. `npm install -g @musistudio/claude-code-router@1.0.73`
2. 恢复 `~/.claude-code-router/config.json`（**api_key 改回占位符，新设备重新填真值**）[建议]
3. logs/pid 可重建，不必备份 [建议]

---

## 6. DP/Qwen Launch Chain（S1-E）

> 本小节由我直接只读核实（PowerShell Profile + npm shim + 配置逐段追踪）。

### 6.1 快捷命令定义（PowerShell Profile）

`<HOME>\Documents\WindowsPowerShell\Microsoft.PowerShell_profile.ps1`（284B，Windows PowerShell）定义两个 **PowerShell 函数** [事实]：

```powershell
function qwen {
    $env:CLAUDE_CODE_AUTO_MODE_SERVER = "0"
    ccr code --model Qwen3.5-122B-A10B --permission-mode auto @args
}
function deepseek {
    $env:CLAUDE_CODE_AUTO_MODE_SERVER = "0"
    ccr code --model DeepSeek-V4-Flash-0731-W8A8 --permission-mode auto @args
}
```

### 6.2 完整启动链（逐段核实）

```
deepseek / qwen            # PowerShell 函数（$PROFILE 加载）
  → $env:CLAUDE_CODE_AUTO_MODE_SERVER="0"
  → `ccr`（npm shim @musistudio/claude-code-router）
    → `code --model DeepSeek-V4-Flash-0731-W8A8` / `--model Qwen3.5-122B-A10B`
    → CCR config.json Router → Provider `dlut` (aigw.dlut.edu) → 模型请求
```

- **DP vs Qwen 仅差 `--model` 参数**；两者的 `ccr` 二进制、CCR 配置、provider 完全相同 [事实]。
- **共用依赖**：同一 `ccr` shim + 同一 `~/.claude-code-router/config.json` + 同一 `dlut` provider + 同一 PowerShell Profile [事实]。
- **独立点**：只有传入 CCR 的 `--model` 不同 [事实]。
- **依赖**：PowerShell Profile 被加载（Windows PowerShell 5.1 的 `Documents\WindowsPowerShell\...profile.ps1`）+ `ccr` 在 PATH（npm 全局 bin）[事实]。
- **C 盘依赖**：`ccr` shim 在 `<HOME>\AppData\Roaming\npm\`；provider 真值是网关 URL；**无其它 C 盘硬编码** [事实]。

### 6.3 平行：Codex 侧的 DP/Qwen（同一网关）

`.codex/qwen.config.toml` 指向 `base_url="http://127.0.0.1:4444/v1"` + `env_key="AIGW_DLUT_EDU_API_KEY"`；`.codex/deepseek.config.toml` 选 `DeepSeek-V4-Flash-0731-W8A8`。→ **Codex 同样经本地 4444 端口（CCR/路由代理）到 dlut 网关**，凭据走同名环境变量 [事实/推断]。

### 6.4 新设备恢复 DP/Qwen

1. 装 Node/npm；`npm install -g @musistudio/claude-code-router@1.0.73` [建议]
2. 恢复 `~/.claude-code-router/config.json`（dlut api_key 重新录入）[建议]
3. 恢复 `...\Documents\WindowsPowerShell\Microsoft.PowerShell_profile.ps1`（两个函数）[建议]
4. 设置环境变量（Codex 侧 `AIGW_DLUT_EDU_API_KEY` 等，按字段名重设）[建议]
5. 校验收敛：确认 `<HOME>\AppData\Roaming\npm\ccr` 在 PATH（新设备同名用户目录或改 PATH）[建议]

---

## 7. Agent Sessions and Knowledge Preservation（S1-B/E）

### 7.1 不可替代的工程知识（按可信度排序）

| 资产 | 路径 | 类别 | 可重建 | 建议处置 |
|---|---|---|---|---|
| **Claude Code memory**（140+ 条）| `.claude/projects/C--Users-<HOME>/memory/` | PROJECT_KNOWLEDGE | **否** | **选择性归档进仓库**（如 `docs/knowledge/` 或 `.claude/memory` 随身）；这是 Chordins 独家结论链 |
| **根级 307 份报告** | `chordin_event_crawler/*.md` | PROJECT_KNOWLEDGE | 否 | **进 Git**（已随仓库存在，只是未纳入版本管理）|
| **会话记录** `.jsonl`（130+，203M）| `.claude/projects/C--Users-<HOME>/*.jsonl` | AGENT_SESSION | 否 | **体积大、含对话与可能敏感信息**：建议仅**选择性**归档（保留 M4/M6/M7 关键任务），不整库进 Git |
| 根级 `_proto_*.json`/`._*.txt` | `chordin_event_crawler/._proto_*.json` 等 | RUN/调试产物 | 可重建 | 不备份 |
| SOURCE_TRUST_MATRIX.md | `chordin_event_crawler/chordin_event_crawler/SOURCE_TRUST_MATRIX.md` | PROJECT_KNWO | 否 | 进 Git |

### 7.2 判断

- **memory 是"蒸馏后的知识"，会话是"原始过程"**：跨设备恢复的**最小必要集是 memory + 报告**；会话作为完整审计可选择性备份 [判断]。
- Chordins 的"工程决策"已在 140+ memory 条目中成文的占绝大多数，散落在 203M 会话里的增量有限，**不必整库迁移** [判断]。

---

## 8. Credential and Security Boundaries

### 8.1 仓库侧：**无凭据** [事实]
- `.env`/credentials/keys/pem 全缺失；源码 grep 到的 `token/secret/password/api_key` 均为普通标识符（public 古典乐场馆，无鉴权适配器）。
- → 仓库可整体安全进 Git，**无需脱敏**。

### 8.2 个人环境侧（凭据风险区，按字段名记录，**不取值**）
- **Claude Code**：`.claude.json` 含 `userID`/`machineID`（身份标识，非密钥）；`settings*.json` 无凭据；**未见 API key 存储**（本会话模型走 Anthropic 账户；DP/Qwen 走 CCR）[事实]。
- **Codex**：`.codex/auth.json`（4KB，ChatGPT OAuth 登录态，`preferred_auth_method=chatgpt`）→ **必须重新 login**；`.codex/qwen.config.toml` 的 `env_key="AIGW_DLUT_EDU_API_KEY"` → **环境变量**，按字段名重设 [事实]。
- **CCR**：`~/.claude-code-router/config.json` 的 `Providers[].api_key`（dlut 网关）→ **值已脱敏**，恢复时重新录入；顶层 `APIKEY="local-secret-123"` 为占位 dummy [事实]。
- **DP/Qwen 快捷命令**：PowerShell 函数本体无凭据；凭据全走 CCR `config.json` 与 Codex 环境变量，**Profile 可明文备份** [事实]。

### 8.3 处置建议
- 所有含凭据的**配置只备份"结构模板"（字段名/占位符版本）**，真值**在新设备上重新授权/重新录入**，绝不以明文进 Git 或备份 [建议]。
- 备份清单：CCR `config.json`（api_key→占位符）、Codex `auth.json` **不备份**（login 重造）、Profile（无凭据，可备份）[建议]。
- 会话 `.jsonl` 视为"可能含敏感内容"，整库移动时**加密传输/存储** [建议]。

---

## 9. C-Drive Path Dependencies（S1-B/E 汇总）

**仓库内硬编码 `<HOME>\...` 的 5 个文件**：[事实]（详见 §2.5）
1. `m6_ncpa_publish_driver.py`（绝对路径 ×3）
2. `m6_ncpa_source_url_fix_driver.py`（绝对路径 ×3）
3. `m7_bmh_redelivery_driver.py`（绝对路径 ×2 + 读主根 M4_S3_RUNS/20261204-161151）
4. `m4_s5_s1_root_sIVxcE/publish_driver.py`（绝对路径 ×3）
5. `tests/test_h1v1_program_cleanup_verification.py`（测试 fixture 绝对路径）

**跨设备迁移首要动作 = 将 1–4 改为 `Path(__file__).resolve().parent` 风格（对标 `m7_bj_status_transition_driver.py`），并解除 `prepare_shoac_publish.py` 对 `.m7_shoac_real_run_20261126_1346` 与 `m4_s5_s1_root_sIVxcE/.../20261124-113544-948074` 的引用** [建议]。

**Agent 环境 C 盘依赖** **[事实]**：
- **Codex** `config.toml`：大量 `<PROGRAMFILES>\WindowsApps\OpenAI.Codex_26.1123.13983.0_x64__...\`（codex.exe/node.exe/node_repl.exe/notify/CODEX_HOME/NODE_REPL_*）——**特异于 Codex App 版本与安装路径**；`CODEX_HOME=<HOME>\.codex`；mpc_servers 的 pipe 名。
- **CCR** `~/.claude-code-router/config.json`：**无 C 盘路径依赖**（provider 为 http URL）；`ccr` shim 在 `<HOME>\AppData\Roaming\npm\`.
- **PowerShell Profile**：`<HOME>\Documents\WindowsPowerShell\...`（Windows PowerShell 5.1 路径，若用 PowerShell 7 在 `Documents\PowerShell\`）。
- **DP/Qwen**：依赖 `ccr` shim + Profile + CCR 配置；无其它 C 盘硬编码。

---

## 10. Git Inclusion / Exclusion Recommendations（S1-B）

| 顶层项 | 类别 | 进 Git? | 说明 |
|---|---|---|---|
| `chordin_event_crawler/`（源码+fixtures+tests+pyproject/requirements）| PROJECT_SOURCE | **Y** | 唯一真正需要版本管理的 |
| `chordin_event_crawler/SOURCE_TRUST_MATRIX.md` | PROJECT_KNOWLEDGE | **Y** | 来源登记 |
| `scripts/` | PROJECT_SOURCE | **Y** | 入口（先修硬编码路径）|
| 根级 `*.md`（307 份报告）| PROJECT_KNOWLEDGE | **Y** | 历史决策记录 |
| 根级 `m?*_driver.py` + `verify_*.py` | PROJECT_SOURCE | **Y（修路径后）** | 一次性驱动 |
| `M4_S3_RUNS` / `M4_S3_CURRENT` / `M4_S5_S2_rendered` | PRODUCTION_DATA | **N** | 独立备份；gitignore |
| `M4_S2/M4_S3_validation_output` | RUNTIME_DATA | N | 可重建 |
| `m4_s5_s1_root_sIVxcE`（11 月段历史）| PRODUCTION_DATA | **N** | 独立备份；gitignore |
| 全部 `.m*_*/._m*_*` task 目录 | RAW_EVIDENCE/RUNTIME | **N** | 独立备份；gitignore |
| `__pycache__`、`.pytest_cache`、`*.sqlite`、`*.ndjson`、`*.html` 证据 | RUNTIME/REBUILDABLE | N | gitignore |
| `_proto_*.json`、`._*.txt` 调试产物 | REBUILDABLE_CACHE | N | 可弃 |

**Git 初始化本身属"修改仓库" — 本任务只读，未执行**；上述为 S1 实施建议 [建议]。

---

## 11. Cross-Device Recovery Plan（S1-E）

启动链与依赖已在 §3/§5/§6 核实，本计划可直接执行（需用户批准的步骤在 §13 标注）。

### 第 0 步：先备份不可重建资产（当下可在本机做）
1. 备份 `.claude/projects/C--Users-<HOME>/memory/`（140+ 条 Chordins 知识，756K）→ **加密归档**。
2. 备份 `M4_S3_RUNS`（4 个）+ `m4_s5_s1_root_sIVxcE/M4_S3_RUNS`（8 个）全部 delivery + 关键 task 证据 NDJSON。

### 第 1 步：源码进 Git 并在新设备克隆
3. 修 5 个硬编码 C 盘路径驱动 → 初始化 git（`.gitignore` 按 §10）→ push 只含源码/报告。

### 第 2 步：恢复 Agent 工具（依赖已核实）
4. 安装 Python ≥3.10 / Node/npm。
5. 恢复 Claude Code：装 `claude` CLI + 迁移 `.claude.json` 作用域（`userID`/`machineID` 重生成）+ `settings.json`/`settings.local.json` + 重装官方插件市场。
6. 恢复 CCR：`npm install -g @musistudio/claude-code-router@1.0.73` → 恢复 `~/.claude-code-router/config.json`（`api_key` 填占位符，重录 dlut 真值）。logs/pid 可重建。
7. 恢复 Codex：装 Codex App/CLI → **重新 `codex login`（重建 `auth.json`，不备份旧值）** → 恢复 `config.toml`/`deepseek.config.toml`/`qwen.config.toml`（改 C 盘 install 路径到新机版本）+ 设 `AIGW_DLUT_EDU_API_KEY` 环境变量。

### 第 3 步：恢复快捷命令与数据
8. 恢复 PowerShell Profile：重建 `Documents\WindowsPowerShell\Microsoft.PowerShell_profile.ps1` 的两个函数（`deepseek`/`qwen` → `ccr code --model ...`）。确认 `ccr` shim 在 PATH。
9. 复制数据空间（M4_S3_RUNS + task 证据）到固定运行根；**先把驱动/脚本的 absolute 引用改指新根**。
10. 恢复 memory/知识归档到新机 `.claude/.../memory/`。

### 关键前置
- **先解除所有 `<HOME>` 与 `<PROGRAMFILES>\WindowsApps\OpenAI.Codex_<ver>` 硬编码**（§9），否则脚本/Codex 配置在新设备路径不同即断 [建议]。

---

## 12. Risks and Migration Preconditions

| 风险 | 等级 | 前置条件 |
|---|---|---|
| 双根分裂 + `prepare_shoac_publish`/驱动对陈旧根硬编码引用 | 高 | 先解除 `.m7_shoac_real_run_20261126_1346`、`m4_s5_s1_root_sIVxcE/.../20261124-113544-948074` 引用，再归一/归档 11 月段 |
| 5 个驱动硬编码 C 盘路径 | 高 | 改为 `__file__` 相对路径 |
| memory（140+ 条 Chordins 知识）只在个人环境 | 高 | 立即加密备份 + 选择性入库 |
| CCR/DP-Qwen/Codex 凭据 | 高 | 只备份结构模板（CCR config api_key→占位、Codex auth 不备份），真值新设备重授权（字段名已核：CCR `api_key`、Codex `auth.json`/`AIGW_DLUT_EDU_API_KEY`）|
| 历史证据（199 NDJSON / HTML）散落 task 目录 | 中 | 独立备份，gitignore |
| 会话 203M 含对话 | 中 | 选择性归档 + 加密传输 |
| 无 venv/锁文件 | 中 | 补 `requirements.lock` |
| 渲染层落后当前交付（20261122 < 20261205）| 低 | 可选重渲染 |

### 明确禁止（本任务红线，未执行）
- 未修改/删除/移动任何既有文件；未改 `.codex`/`.claude`/CCR/Profile/环境变量；未装/卸/升级工具；未 init git；未迁移数据；未重建 SQLite；未跑采集/发布/切指针；未改 Frozen Core；未编辑 Notion；未输出密钥值 [确认]。

---

## 13. Recommended S1 Implementation Order

1. **立即可做（只读之外，需用户批准）**：加密备份 `.claude/.../memory/` + `M4_S3_RUNS` + `m4_s5_s1_root_sIVxcE` 证据。
2. **修硬编码路径**（仍不改数据）：将 4 个驱动改 `__file__` 相对；将 `prepare_shoac_publish.py` 的两个历史依赖改为可注入/可配置参数。
3. **进 Git**：初始化 + `.gitignore`（§10）+ 提交源码/报告（含 307 份 md）。
4. **Agent 配置模板化**（§3/§5/§6 完成后）：导出 Codex/CCR/Profile 的"无凭据结构模板"入库。
5. **双根归一**：确认 `m4_s5_s1_root_sIVxcE` 处置（归档为只读历史 or 合并主根），经独立决策。
6. **知识入库**：将 140+ memory 选择性汇总为仓库 `docs/knowledge/`（不整库搬家）。
7. **跨设备恢复演练**：在新机按 §11 顺序验证。

> ⚠️ **第 3、5、6 步涉及修改仓库/迁移，均需用户明确批准，本任务未执行。**

---

*本报告为只读盘点，全部 13 节已由主流程直接核实完成（原两子代理扫描超时未返，未采用其结果）。凭据仅记录字段名，未输出任何值。*
