# Chordins 项目工程与仓库规范总则（Multi-Agent 通用）

所有在该仓库的工作副本（远端 `caihanzheng17-gif/chordin_event_crawler`，分支 `master`；`docs/` 作为文档归档；本规则与绝对路径无关、可在任意机器/系统上以仓库根为准执行）上工作的开发者与 AI Agent（包括 GPT、DP、Antigravity 等），必须严格遵守以下目录结构、架构边界与协作纪律。**仓库根 = 任意克隆位置；跨设备以 Git 为唯一基线，本机工作路径（如 Windows 下 `C:\Users\98593\Documents\Chordins\chordin_event_crawler`）不作为规范路径依赖。**

---

## 一、仓库目录规范（严禁污染根目录）

仓库根目录只允许保留 **6 个入口/配置文件 + 4 个规范目录**：

- **根目录文件**：`.gitignore`、`.python-version`、`README.md`、`pyproject.toml`、`requirements.txt`、`uv.lock`
- **规范目录**：
  - `chordins_core/`：核心 Python 包（`models/`、`pipeline/`、`sources/`、`fixtures/`）
  - `tests/`：全部 `pytest` 测试文件
  - `scripts/`：所有运行脚本、smoke 脚本、M4 发布/渲染工具、一次性修复与验证驱动脚本
  - `docs/`：全部文档与归档数据

**禁止事项**：

1. 禁止在仓库根目录新增 `.md` 报告、`.py` 脚本、`.csv` 对比表或临时数据目录。
2. 禁止恢复或向历史嵌套目录（如 `chordin_event_crawler/`、`m4_s5_s1_root_sIVxcE/`）写入新文件。
3. 新建文档必须按内容性质直接放入 `docs/` 对应子目录，并在 `docs/README.md` 中补充索引：
   - `docs/architecture/`：总体架构、数据层设计、工程结构基线
   - `docs/delivery/national/` 与 `docs/delivery/cities/<city>/`：正式交付、阶段关闭、城市接入报告
   - `docs/sources/`：跨来源匹配、来源信任矩阵、来源生命周期文档
   - `docs/verification/`：架构验证、数据质量审计、只读核对与验收报告
   - `docs/archive/`：已完成历史阶段记录与配套明细 CSV

---

## 二、代码、脚本与文档引用规范

1. **脚本路径基准**：放在 `scripts/` 下的脚本若需定位仓库根目录，统一使用 `Path(__file__).resolve().parents[1]`，禁止依赖工作目录或硬编码 `parent`。
2. **包结构稳定**：保持 `pyproject.toml` 中 `chordins_core` 的包发现配置不变，不擅自重命名核心包，不把 `fixtures/` 打入发布包。
3. **文档与链接规范**：
   - 保留原始文件名与历史结论，禁止随意删除或覆盖历史报告。
   - 移动文档必须使用 `git mv` 保留重命名历史，并同步修复跨目录 Markdown 相对链接。
   - 修改 `README.md` 或 `docs/` 后必须校验所有本地相对链接均有效。

---

## 三、严格保护边界（未经明确授权禁止修改）

1. **Frozen Core**（禁止非授权业务逻辑改动）：
   - `chordins_core/models/event.py`
   - `chordins_core/pipeline/dedup.py`
   - `chordins_core/pipeline/identity.py`
   - `chordins_core/pipeline/event_diff.py`
   - `chordins_core/pipeline/event_lifecycle.py`
   - `chordins_core/pipeline/quality_flags.py`
   - `chordins_core/pipeline/validate.py`
2. **推荐门槛与主链**：`is_recommendable = VERIFIED + CLASSICAL` 语义与 M4 推荐主链不得擅自修改；不因跨来源相似自动合并权威 `Event`。
3. **正式数据与运行指针**：严禁擅自修改 `M4_S3_CURRENT/current_run.json`、`M4_S3_RUNS/`、`wu_national_project_leads.db` 及其他本地正式数据/运行目录。
4. **架构边界**：五层架构（Discovery / Project Lead Lifecycle / Concrete Event Confirmation / Evidence Claim & Fact Assessment / Existing Event Pipeline & M4）为逻辑分层，不拆分为微服务；未实施阶段不得写成已完成；无正式确认场次的来源/城市不得写成已正式上线。

5. **概念边界（「先发现，后完善」）**：以下概念彼此独立，不得混淆，亦不互相派生：
   - **Discovery**：尚未形成足够具体的演出场次、或仍须确认真实性的线索（如审批区间、项目预告）。
   - **Event**：已确认真实、具体的演出场次（具体日期 + 场馆 + 标题 + 官方证据，构成真实性；`start_time`/`program`/`performers` 为**可补充字段**，属字段充实度而非真实性）。
   - **字段完整度**：描述 Event 当前信息是否齐全，**不等同于真实性**。缺少 `start_time` 一个可补充字段，不应单独成为「真实、具体、证据充分场次」失去推荐资格的理由。
   - **字段补充**：后续从可靠来源（如 `art_1701` 逐场页、票务源）补充 `start_time`/`program`/`performers`。**不伪造、不填充默认值、不推测时间**；`start_time=None` 保留为真实缺失值。当一个可补充字段缺失时，来源可（且仅当真实性/分类均确认时）经**来源级** `_confirm_verified` 通道（参照 `sources/njsjy`、`sources/cpo`）提升为 VERIFIED 进入推荐。
   - **分类**：由冻结 `classify` 判定 `CLASSICAL`/`MIXED`/`None`；未确认（None）是分类缺口，不是缺 start_time，不得自动提升。
   - **推荐资格**：按既定 `is_recommendable = VERIFIED + CLASSICAL` 判定（`recommend.py`），不因字段充实度单独放宽，也不因缺 `start_time` 单独排除已 VERIFIED+CLASSICAL 的场次。
   - **ProjectLead**：项目/巡演线索，**不直接作为推荐事件**；仅经 Concrete Event 确认且真实性成立后方可升华。
   - **城市覆盖**：历史供给、当前发现、来源能力与推荐增量的综合评估（吴氏历史停靠 ≠ 当前逐场覆盖 ≠ 存在的 Adapter）。
   任何来源级 `_confirm_verified` 提升必须：仅在 `music_scope ∈ MusicScope.ALL` 且 authenticity 字段齐备时触发；`start_time`/`ticket_status` 保持 None/UNKNOWN 不虚构；作用域严格限本来源，不改 Frozen `validate`/`recommend`/`classify`，不改全局契约。

---

## 四、多 Agent 协作与 Git 提交纪律

1. **先查后动**：动手前必须先执行 `git status --short --branch`、`git fetch origin`、`git log -5 --oneline`。
2. **隔离他人未提交工作**：若工作区存在其他 Agent 或 Owner 正在进行的未提交修改/未追踪文件，严禁覆盖、移动、stash、reset 或混入自己的提交。
3. **精准暂存**：严禁使用 `git add .` 或 `git add -A`，必须按文件路径显式 `git add <file>`。
4. **提交前必检**：
   - 运行 `git diff --check`；
   - 涉及代码/脚本/测试路径变动时，运行相关 `pytest`（`.venv\Scripts\python.exe -m pytest`）并如实报告结果（含跳过/失败项，不得虚报全过）；
   - 确认 `git diff --cached --stat` 只包含本次任务范围内的文件。
5. **安全同步**：禁止 `--force` 强推、禁止擅自 amend/rebase/squash 既有提交；若远端存在新提交或分叉，立即停止并报告。

---

## 五、高效读取与验证原则

1. 优先使用文件列表、`git ls-files` 和 `git grep` 定位目标，避免全文读取无关历史报告或全部源码。
2. 交付报告只陈述在工具输出或文件中实际观察到的路径、符号、测试数与提交哈希，未验证项明确标注未验证。
