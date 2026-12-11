# CHORDINS_PHASE_CLOSEOUT_AND_SYNC_REPORT_20261210

- 日期：2026-12-10（北京时间东八区）
- 性质：Chordins 全项目阶段性同步 + 香港来源建设阶段关闭（非香港专项提交）
- 仓库：`chordin_event_crawler`（`~/Documents/Chordins/chordin_event_crawler`）
- 作者：DP（负责人已授权）

---

## 1. 香港来源建设阶段关闭结论

香港本地来源建设阶段于 2026-12-10 正式关闭。**阶段关闭不等于停止日常运行与维护**——各正式
来源的 `run_*.py` 继续按既定周/日常节奏运行，正式数据读路径与 `current_run` 不受影响。

**正式投放来源（ACTIVE）：**

| 来源 | slug | 阶段 | 正式 delivery_id | 备注 |
|---|---|---|---|---|
| 香港管弦乐团 HK Phil | `hkphil` | **ACTIVE**（R2） | `20261210-111400-007675` | 真实 56 场 / recommendable 42 / 香港窗内 INCLUDED 5 |
| 香港艺术节 HKAF | `hkaf` | **ACTIVE**（R4） | `20261210-133949-437623` | 92 场全香港；11 CLASSICAL 全窗外=远期发现层 |
| 康文署 LCSD | `lcsd` | **ACTIVE**（R4） | `20261210-145414-247553` | 14 场 / 3 CLASSICAL 窗外；最新正式基线 |

**暂缓来源及理由**（本轮不重启，除非出现实际数据缺口）：

- **HKSL 香港小交响（`hksl.org`）** — 暂不独立开发：自有域本环境 https 000/403/301 持续波动
  不可直取；经香港艺术节源可发现其场次，已有间接覆盖。后续如需增密再评估 hksl 连通（采集代理
  策略，非逆向）。
- **HKCO 香港中乐团（`hkco.org`）** — DEFER：中乐为主，古典相关性低（仅边界）；艺术节源可顺带
  发现，不作独立目标。
- **西九文化区（`westkowloon.hk`）** — DEFER：连通受限（301 封堵）+ 古典价值低，不作投入。
- **URBTIX / HK Ticketing** — 票务旁路（不作源）：JS 挑战墙，仅作购票旁路，**绝不逆向鉴权**。
- **澳门** — 无真实数据：产品地域含港澳，但澳门无可采集数据，不虚构。

**后续原则**：阶段关闭后**只根据实际数据缺口**决定是否重启来源扩张，不预设新城市/新来源开发。
香港阶段属 Chordins 全项目阶段性同步的一部分。

## 2. 最新正式 M4 delivery_id

- **delivery_id：`20261210-145414-247553`**（cutting run，`current_run` 已切换成功）
- 输入来源：**19**（含 HK Phil / HKAF / LCSD 三个正式香港来源）
- `observations=915` / `recommendable_rows=218` / `INCLUDED=71` / `on_sale=30`
- `rebuild` PASS、指针冒烟 OK；六城（北京/上海/深圳/广州/天津/香港）INCLUDED 零回归
- 历史归档（`20261209-225954-000948`、`20261210-111400-007675`、`20261210-133949-437623`、
  `20261210-145414-247553`）完整保留，作为回滚依据；未清理任何既有证据。

> 本阶段不修改正式 M4 数据及 `current_run`，仅作阶段状态登记与版本同步。

## 3. Git 同步起点、提交记录与推送结果

**同步起点（本任务开始时的 Git 状态）：**
- 分支：`master`（唯一分支；远端 `origin/master`）
- 本地 `HEAD`：`b74c8a3` `fix: parse Shanghai narrative stops in Wu Promotion`
- `origin/master`：`6495ab5` `feat: add Wu Promotion national tour project-lead discovery layer`（最后推送 2026-12-08）
- 本地领先远端 **1 commit**（`b74c8a3` 未推送）
- 工作区存在：9 个 modified 跟踪文件 + 约 266 个 untracked 路径（源码/测试/fixtures/正式报告 + 运行候选目录）

**本次提交计划（按逻辑分组，少量清晰 commit，实际已全部完成）：**
提交均在 `master` 上，基于既有 HEAD；远端原落后本地 1 个提交，本次将连同领先提交一并
fast-forward 推送（非强制覆盖）。推送曾一度因 GitHub 443 连接重置超时而失败，短暂重试后
**推送成功**（`6495ab5..232a5e0 master -> master`），远端已含全部 5 个提交。

### 3.1 Git 提交记录（本次，按逻辑分组）

| commit | 说明 |
|---|---|
| `2bc79fc` | feat: add HK Phil / HKAF / LCSD / NJ SJY / TJYY8 regional sources（5 adapter + 5 runner + 5 测试 + 5 fixtures） |
| `adc3494` | feat(pipeline): add 南京/天津/香港 to CITY_TZ & city canonical + ignore run dirs（city 门配置 + 测试 + .gitignore） |
| `93bc449` | feat(wu): national project-lead stops + trust-matrix source registry（Wu 全国线索 + SOURCE_TRUST_MATRIX 登记） |
| `232a5e0` | docs: sync all accepted phase reports & delivery records（正式报告/审计/索引 + DQ CSV + 本收尾报告） |
| `b612355` | docs: finalize phase closeout report with push/remote-sync results（本报告收尾定稿） |
| `b74c8a3` | （既有领先提交）fix: parse Shanghai narrative stops in Wu Promotion |

### 3.2 推送结果

- 全部提交均已推送：远端 `origin/master` 已更新至最终 `b612355`
  （`6495ab5..232a5e0` → 再 `232a5e0..b612355`，两次均 fast-forward），含全部 **6 个提交**
- `git status -sb`：`## master...origin/master`（无 ahead / 无 behind），**本地与远端完全同步**
- 工作区 `nothing to commit, working tree clean`
- 推送过程因 GitHub 443 连接重置/超时**间歇失败**，经**短暂/持续重试**最终成功
  （`b612355` 最后一次重试第 4 次成功）；未强制覆盖、未重写历史、未丢失任何提交

## 4. 本次纳入同步的工作范围

**正式源码 / Adapter / Runner：**
- `chordins_core/sources/`：新增 `hkaf.py`、`hkphil.py`、`lcsd.py`、`njsjy.py`、`tjyy8.py`；
  修改 `wu_promotion.py`（上海叙事 stops）、`wu_project_lead.py`（全国非重点城市 stop 证据）
- `chordins_core/pipeline/`：`normalize.py`（城市归一：南京市/天津市/香港+别称）、
  `recommendation_filter.py`（`CITY_TZ` 扩 南京/天津/香港 + `Asia/Hong_Kong`）
- `scripts/`：新增 `run_hkaf.py`、`run_hkphil.py`、`run_lcsd.py`、`run_njsjy.py`、`run_tjyy8.py`

**自动化测试及 fixture：**
- `tests/test_{hkaf,hkphil,lcsd,njsjy,tjyy8}_adapter.py`（新增）+ 修改的 Wu/城市门/去重测试
- `chordins_core/fixtures/{hkaf,hkphil,lcsd,njsjy,tjyy8}/`（真实离线 fixture）

**正式项目文档 / 阶段总结 / 索引（纳入版本管理的 `*.md` + 1 份对照 CSV）：**
覆盖北京/上海 V1.1（`BJ_SH_*`、`BEIJING_*`）、M1–M7（多源运行时、跨源匹配、来源生命周期、
广州 GSO/Xinghai、深圳、吴氏全国源、审批候选等）、R1 南京/天津、R2/R3/R4 香港、
Runtime Data Layer（S0/S1/S2 工程重组）、V1.4–V1.8 及 DQ 基线等全部已验收阶段报告。
更新：`SOURCE_TRUST_MATRIX.md`（新增南京/天津/HK 来源登记 + 香港阶段关闭 §1b）。

## 5. 明确排除的文件类型及原因

- **正式运行数据 / NDJSON 采集证据 / SQLite 投影**：所有 `*.db`/`*.sqlite`、M4 candidate CSV、
  manifest、NDJSON、抓取 HTML —— 均属可复算投影或运行证据（`.gitignore` §2/§3/§4 规则）。
- **运行/候选目录**：根目录隐藏运行目录 `.hk_* / .r1_* / .r2_* / .r3_* / .r4_*`（本次新增
  ignore 规则），内含 `.db`、candidate CSV、manifest、scrape HTML、临时 scratch 脚本 —— 均非源码。
- **`current_run` 指针及运行归档**：`M4_S3_RUNS/`、`M4_S3_CURRENT/` 等正式归档按既定规则保护，
  不因本轮同步移动、删除或重新组织。
- **API Key / 凭据 / 环境变量**：`.env`、`auth.json`、`.claude/`、`.codex/` 等（`.gitignore` §7）。
- **未验收实验文件 / 无关个人文件**：无相关文件被纳入。
- 历史运行数据与正式归档继续按既定规则保护，未作任何改动。

## 6. 尚未同步的已完成工作（如有）及原因

暂无应纳入而本次未纳入的已完成正式工作。本轮已覆盖记忆索引与既有交付报告中全部已验收、
此前未同步的来源实现、测试、fixtures 与正式报告。被排除的均属运行证据/敏感文件（见 §5），
其归档位置保持不变，不影响正式数据读路径。

## 7. 测试结果与最终 Git 工作区状态

**测试结果（`.venv`，Python 3.12）：**
- 全量：**1848 passed, 3 skipped**（3 个 skip 均为本环境无符号链接创建权限导致，与代码无关）
- 新增/修改来源测试集（hkaf/hkphil/lcsd/njsjy/tjyy8/wu_project_lead/wu_shanghai_narrative/
  m4_s3_recommendation_filter/dedup_d1_boundary）：**150 passed**

**最终工作区状态：**
- `git status`：**nothing to commit, working tree clean**
- `master...origin/master`：**无 ahead / 无 behind**，本地与远端完全同步
- 根目录在 `.gitignore` 保护下的运行证据/候选目录（`M4_S3_RUNS/`、`M4_S3_CURRENT/`、`.hk_*`、
  `.r1_*`/`.r2_*`/`.r3_*`/`.r4_*` 等）按预期不被跟踪，未作任何移动/删除/重组。

## 8. 仍待后续推进的工作

- 香港阶段虽关闭，但各正式来源（HK Phil/HKAF/LCSD）的**日常运行与维护**继续，除非出现实际数据缺口否则不重启来源扩张。
- 暂缓来源（HKSL/HKCO/西九/URBTIX）仅在数据缺口出现时再评估（遵守非逆向访问控制原则）。
- `njsjy`（江苏大剧院）/ `tjyy8`（天津演艺网）为**已实现未正式交付**来源：`njsjy` 恒 NEEDS_CHECK
  （缺逐场 `start_time`，唯一前置=出现非逆向可读逐场时间源，需 owner 另立项）；`tjyy8` 已实现并
  真实验证但未进入任何正式交付 input。
- 正式 M4 数据与 `current_run` 保持现状，仅按既有多源规则维护，不改动 Frozen Core / Event schema / 推荐逻辑。
