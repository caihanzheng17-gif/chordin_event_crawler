# 任务 B：SHOAC Program Enrichment 受控真实运行验证

- 执行：2026-12-02（项目时区）；性质：**验证，非开发**。
- 依据实现：已验收的 `scripts/run_shoac.py`（REAL 模式 `_collect_events_real` → `shoac.fetch_project_detail` + `shoac.extract_program`）与 `sources/shoac.py::extract_program`。
- **未修改任何代码 / 测试 / fixtures / Frozen Core / 推荐规则 / classifier**；未发布；**未改 `M4_S3_CURRENT/current_run.json`**（仍 `20261201-201121-900717`）；未覆盖历史归档；未编辑 Notion。
- 前置文档：`M6_SHOAC_PROGRAM_BEHAVIOR_VERIFICATION.md`、`M6_SOURCE_QUALITY_IMPROVEMENT_PRIORITY.md`（其 §2.1 明示"整目录可达占比 UNKNOWN，须一次 --real 实测"——本任务即为此标定）。

---

## 1. 执行与隔离

一次低频真实采集，输出写入**全新隔离目录**，规避既有产物：

```
PYTHONUTF8=1 python scripts/run_shoac.py --real \
  --audit-dir .m7_shoac_program_real_run_20261202/audit \
  --out    .m7_shoac_program_real_run_20261202/shoac.sqlite
```

- `RUN_ID = ba9dbdd44eea4c809e4d2bb984ad6015`；`EXIT=0`；`REBUILD_STATUS=OK`（1 run / 0 skipped / 73 obs / 73 projected）。
- `REAL_MODE: 0 project-level network/parse failures`——Discovery + 每个项目的 show-detail + project-detail 全成功。
- 未修改既有 `M4_S3_RUNS/*` / 未触碰 `current_run.json`；新目录 `.m7_shoac_program_real_run_20261202/`（NDJSON + sqlite + run_console.txt + 抽样响应）。

## 2. 真实采集覆盖范围

| 指标 | 实测 |
|---|---|
| 发现项目总数 | **48**（Discovery 单页在售目录；Discovery 完整性=UNKNOWN，Route A 既有口径） |
| 事件总数 | **73**（1 项目 ≤ N 场次） |
| 有 project-detail（成功取得） | **48/48**（failures=0 → 全项目 detail HTTP200 且解析成功） |
| 含 `曲目/演出曲目` 区块 | 抽样佐证（见 §3），整目录精确数受 heading 选择器严格性影响 |

在售目录构成：大量新年音乐会/圆舞曲/芭蕾《天鹅湖》/《卡门》/影视交响（星际穿越/权力的游戏/爱乐之城/久石让）/国风武侠《笑傲江湖》/细语合唱（籁之音系列）等冬季档；纯古典占少数。

## 3. Program 提取覆盖率

| 指标 | 实测 |
|---|---|
| 成功提取 program 的项目数 | **2 / 48** |
| 成功提取 program 的事件数 | **2 / 73**（每项目恰 1 场含节目单块） |
| program 为空的事件数 | 71 / 73（46 个项目） |

- **2 个正例**：
  1. `1321484064917864448`「探索俄罗斯」音乐节——拉赫玛尼诺夫之夜（12-03，在窗）：program=《帕格尼尼主题狂想曲 Op.43》《第三钢琴协奏曲 Op.30》…→ 真实古典，**如实 VERIFIED+CLASSICAL**。
  2. `1331671548094746624` 游园欢乐颂·上海东方艺术中心童声合唱团2027新年音乐会：program=《你好你好》《踏浪》《Sing》…（童声/流行少儿曲目）。
- **为何 46 个项目 program 空**（代码 + 低频抽样证据，非臆测）：failures=0 → 全项目 detail 成功取得；`extract_program` 返回 None。抽样 6 个空 program 项目（芭蕾/电影/少儿/新年/星际跨界）live detail 复核：5 个 projectDesp **无任何 `曲目`/`演出曲目` 整行标题**（纯营销散文 452–733 字符）；1 个（维也纳圆舞曲乐团新春音乐会，desp **12321 字符**）标题为**变体 `节目单（曲目以现场为准）`**——含"曲目"但非整行 `曲目`/`演出曲目`，`_is_program_heading` 严格选择器未命中 → None。
- **诚实性结论**：空 program = 来源该场/该项目详情未提供干净曲目标题（大部分真无，少数变体标题被严格选择器跳过），**非提取 bug、非伪造**；2/48 是**保守下限**（变体标题项目被计入"无"）。改 heading 识别（加"节目单""曲目单"等变体）可提高覆盖率，但**属于扩实现范围，本验证任务不改、不追数字**。

## 4. 分类变化明细（A/B = program 空 / program 有）

对全部 73 事件用源 classifier (`pipeline/classify.classify`) 重构 A-state（program=""），与 NDJSON 记录的 B-state 对比：

- B 重构忠实性：**0 条不一致**（用记录 program 重算 == NDJSON 记录 music_scope），证明 A/B 重构可信。
- **A == B 的事件数：73/73（0 条变化）**。

| 变化维度 | 计数 |
|---|---|
| music_scope 变化的项目/事件 | **0 / 0** |
| data_status 因 program 变化 | **0** |
| is_recommendable 变化的项目/事件 | **0 / 0**（rec 依赖 program 的事件 = 0） |

- 2 个 program-bearing 事件：游园欢乐颂（合唱）A=CLASSICAL / B=CLASSICAL（title 已 CLASSICAL，program 未改变、也未把非古典少儿曲目"救"为正确分类）；拉赫玛尼诺夫之夜 A=CLASSICAL / B=CLASSICAL（program 据实强化，本就正确）。
- 全量名义可推荐（VERIFIED+CLASSICAL）**13**；该 13 在 A-state 下已是同样集合——**program 未增未减推荐**。

## 5. 合唱/晚会等边界案例（重点观察项）

所有边界事件 **A==B**（program 不改变分类），逐条：

| 事件 | A/B scope | 判定 |
|---|---|---|
| 游园欢乐颂·童声合唱团 | CLASSICAL/CLASSICAL | **合唱误判（title级，program-independent）**：少儿/流行曲目却被标 CLASSICAL；program 内容实为非古典证据但 classifier 忽略 → 误判**未因 program 放大也未修复** |
| 花样年华·成都爱乐合唱团（×2） | CLASSICAL/CLASSICAL | 已知 M6 合唱误判，**原样保留**，与 program 无关 |
| 当巴赫遇见海顿·合唱与管弦乐 | CLASSICAL/CLASSICAL | 标题含巴赫/海顿，判 CLASSICAL 可辩护（非误判） |
| 《后来•遇见》/《好运来》籁之音合唱团（流行合唱） | MIXED/MIXED | 正确未判古典 |
| 《爱乐之城》电影金曲交响 | NON_CLASSICAL/NON_CLASSICAL | 正确 |
| 新年/圆舞曲/芭蕾/影视交响（多数） | None/None | NEEDS_CHECK，未误判 |

**结论**：合唱误判是**既有 title 级 classifier 行为**，完全独立于 program 补全；本次节目补全**未引入、未放大、也未修复**任何误判（与 M6 §2.1 提示的"需实测"口径一致）。

## 6. 请求失败与降级情况

- 网络/解析失败：**0**（`REAL_MODE` 0 条 project-level failure）。
- 降级（program 未取得）：46 个项目 program=None，其中 40+ 为来源无曲目标题、至少 1 个（维也纳圆舞曲）为变体标题被严格选择器跳过——均为**如实 None，无伪造、无异常吞并**（`extract_program` 无标题→None）。
- `REAL_FAIL` 明细：无。

## 7. 实际推荐增量（是否观察到）

| 口径（TODAY） | recommendable | INCLUDED(窗内) | OUTSIDE_WINDOW |
|---|---|---|---|
| 2026-11-27（交付帧） | 13 | 10 | 3 |
| 2026-12-02 | 13 | 12 | 1 |
| **program 贡献** | **0** | **0** | **0** |

**未观察到任何由 program 带来的推荐增量**：13 条可推荐全部在 A-state（无 program）下已成立；program 只把 2 条事件的内容信息补全（信息价值），未改变任何一条的 `music_scope`/`data_status`/`is_recommendable`/INCLUDED。这与验收报告、`M6_SOURCE_QUALITY_IMPROVEMENT_PRIORITY §2.1`（"推荐增益需实测，不承诺"）一致。

## 8. 是否建议纳入下一次正式交付

**建议：可纳入，但明确其收益为"信息完整度"而非"推荐增量"。**

理由：
1. **安全**：0 分类变化、0 推荐变化、0 误判新增；event_id/identity/dedup 不受 program 影响；失败隔离、每项目 detail 至多 1 次。纳入不带来推荐口径漂移。
2. **信息价值真实且可追溯**：本次真实复原 2 条真实古典节目单（拉赫玛尼诺夫之夜）与 1 条合唱节目单（游园欢乐颂，如实、含可复核原文），对"上海最可行动源"的内容缺口是如实补强，不虚构。
3. **但**：当前在售目录古典占比低、多数项目无曲目标题，program 提取覆盖率低（2/48，保守下限）。因此本轮若并入正式交付，**可观察贡献=program 字段增量（信息完整度）**，**对 recommendable/INCLUDED 计数为零影响**——正式交付报告须按此口径表述，不得称"涨推荐"。

**建议动作（若采纳，属下一步开发授权，非本验证）**：把 heading 识别扩展到"节目单/曲目单/（曲目以现场为准）"等变体，可在不改变结果正确性的前提下提升真实覆盖率；该改动会重测、重验，**不在本轮内实施**（本任务验证不做扩范围）。

---

## 9. 局限声明

- Discovery 完整性=UNKNOWN（Route A 既定口径）；本报告以 Discovery 单页返回为"发现集合"边界。
- 含曲目标题项目数整目录精确值未枚举（避免二次高频抓取），以"抽样 6 空项目 5 无标题 + 1 变体标题被跳过 + failures=0"佐证空因；2/48 为**保守下限**。
- 分类变化以源 classifier 确定性重构信任——B 重构 0 不一致已证忠实。
- 未纳入正式交付；`current_run.json` 未动；历史归档未碰。

## 10. 证据路径

- RT.NODE：`.m7_shoac_program_real_run_20261202/audit/SHOAC-ba9dbdd44eea4c809e4d2bb984ad6015.ndjson`（73 事件）、`shoac.sqlite`、`run_console.txt`
- 抽样 detail 复核：`.m7_shoac_program_real_run_20261202/sample/`（低文件；6 空项目 + 1 变体标题项目实时只读复核）
- 采集实现：`scripts/run_shoac.py`、`sources/shoac.py`
