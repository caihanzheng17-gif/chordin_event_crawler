# PHASE2_S6_SZSO_PROGRAM_REALWORLD_VALIDATION_AUDIT_REPORT

**文档类型：** Phase 2 S6 — SZSO 节目单提取 真实世界验证 运行审计报告
**日期：** 2026-11-07
**工程根：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\`
**授权：** 负责人明确批准执行 Phase 2 S6（单次真实联网采集）。
**结论：** **PASS_WITH_CONCERNS** — S5 `_program` 修复在真实采集数据上实证有效：本次 S6 采集的 28 条记录均恢复了真实曲目内容、classify 下游正确转换、NEEDS_CHECK 级联消除、recommendable 比例 46.7%→78.6%。同时如实报告程序提取噪声 4/28（14.3%）：程序覆盖率 100%、真实曲目提取覆盖率 100%、纯错误提取 0%，但存在提取噪声（详见 §5.2b）。未修改任何代码/测试/Schema/Frozen/分类/推荐逻辑；未覆盖 S3 数据。

---

## 1. 运行前检查（pre-flight，全部通过）

| # | 检查项 | 结果 |
|---|---|---|
| 1 | 无既有 `.phase2_s6_run_*` 目录 | ✅ 不存在，可安全新建 |
| 2 | S3 数据未触碰（SHA + mtime） | ✅ NDJSON=`1ef2f99e…` / SQLite=`d48653f8…`，mtime 11-06 19:40 不变 |
| 3 | Frozen/Core 关键 SHA | `run_szyyt.py`=`68f156ff…`、`szyyt.py`=`bf22b2e5…`(S5 修复版)、`models/event.py`=`3bed8d32…`、`test_phase2_szyyt_e2e.py`=`da979454…` 全部一致 |
| 4 | 本次目标路径不存在（dir / db / tmp） | ✅ `.phase2_s6_run_20261107T192809/` 全新 |

## 2. 实际运行记录

| 项 | 值 |
|---|---|
| 数据源 | `szyyt`（深圳音乐厅，唯一源） |
| 运行目录 | `.phase2_s6_run_20261107T192809/` |
| 模式 | **真实联网**（`offline: False`，未用 `--offline`） |
| 运行命令 | `python scripts/run_szyyt.py --audit-dir .phase2_s6_run_20261107T192809 --out .phase2_s6_run_20261107T192809/szyyt_run.sqlite` |
| today | `2026-11-07`（运行当日，默认） |
| run_id | `fee84db60d22424abd18b174f69c69dd` |
| EVENTS_RECORDED | 28 |
| REBUILD_STATUS | OK |
| runs_rebuilt / files_skipped / observations / events_projected | 1 / 0 / 28 / 28 |
| 退出码 | 0 |
| 重试 | 无（仅一次） |

**完整原始 stdout**（原样保留）：
```
=== run_szyyt (Phase 2 S2) ===
  offline      : False
  audit-dir    : .phase2_s6_run_20261107T192809
  out          : .phase2_s6_run_20261107T192809/szyyt_run.sqlite
  today        : 2026-11-07
RUN_ID        : fee84db60d22424abd18b174f69c69dd
NDJSON        : .phase2_s6_run_20261107T192809\szyyt-fee84db60d22424abd18b174f69c69dd.ndjson
EVENTS_RECORDED: 28
REBUILD_STATUS=OK
  runs_rebuilt     = 1
  files_skipped    = 0
  observations     = 28
  events_projected = 28
```

## 3. 产物及 SHA-256

| 产物 | 路径 | SHA-256 |
|---|---|---|
| 运行 NDJSON | `.phase2_s6_run_20261107T192809\szyyt-fee84db60d22424abd18b174f69c69dd.ndjson`（45,466 B） | `e31b1bbc474041b9195705c9b202c0aba2eb53fbb7b8cbd0732bfb0220208695` |
| 运行 SQLite | `.phase2_s6_run_20261107T192809\szyyt_run.sqlite`（163,840 B） | `32125d823a289da0bf15a1e0500231798133c1282eec6008c416131c8aca5d51` |
| 本报告 | `PHASE2_S6_SZSO_PROGRAM_REALWORLD_VALIDATION_AUDIT_REPORT.md` | 见交付回复末尾 SHA |

目录内仅此 2 个文件，**无 `.tmp` 残留**。S3 数据 SHA 复核不变（`1ef2f99e…`/`d48653f8…`），未覆盖。

## 4. Replay 完整性检查

对唯一 S6 NDJSON 执行 `audit_log.replay`：

| 项 | 值 |
|---|---|
| 匹配文件数 | 1 |
| status | **`complete`** |
| corrupted_lines | **0** |
| events | 28 |
| meta.events_emitted | 28（`28==28` 状态 C 一致性 ✅） |
| run_id | `fee84db60d22424abd18b174f69c69dd` |
| 总行数 | 30（1 header + 28 event + 1 meta） |

## 5. 采集统计

### 5.1 observations / events / 唯一性
- observations = 28，events (projected) = 28（`observations==events_projected`，无未投影丢弃）。
- `event_id` 唯一 = 28（无运行内重复）。
- SQLite events 表 28 行 / distinct event_id 28；`is_recommendable=1` 共 22。

### 5.2 program 覆盖率（非空）
- **28 / 28 = 100.0%**（S3: 15/30 = 50.0%）。

### 5.2b 程序提取质量分层（独立复核补充）

需区分"覆盖率"与"提取质量"。程序非空 28/28 不代表 28/28 均"完整且干净"：

| 维度 | 数量 | 比例 |
|---|---|---|
| 有非空 program | 28/28 | 100% |
| 含真实曲目内容 | 28/28 | 100% |
| 纯错误提取（无可读曲目） | 0/28 | 0% |
| **存在提取噪声** | **4/28** | **14.3%** |

**4 条存在噪声的记录**（程序内混入占位/宣传/重复等非曲目内容）：

| # | 场次 | 日期 | 噪声类型 |
|---|---|---|---|
| 1 | 香港影视金曲（万里长城永不倒·香港影视金曲大型交响音乐会） | 2026-12-19 | 尾部残留 `曲目与顺序以当日演出为准！` |
| 2 | 意大利爱乐乐团2027新年音乐会 | 2026-12-27 | 尾部残留 `注：曲目与顺序以当日演出为准！` |
| 3 | 安德拉什·席夫爵士与德累斯顿国家管弦乐团音乐会 **I** | 2027-01-30 | 重复曲目区块 + 现场曲目占位文字 `（曲目以现场演出为准）` + 宣传文案混入（`享誉世界的钢琴家、指挥家、教育家和学术名家 携手世界上历史最悠久的交响乐团之一；`） |
| 4 | 安德拉什·席夫爵士与德累斯顿国家管弦乐团音乐会 **II** | 2027-01-31 | 重复曲目区块 + 现场曲目占位文字 `（曲目以现场演出为准）` + 宣传文案混入（同 I） |

> 席夫爵士两条记录（01-30 / 01-31）暴露了同一页面模板的**双 Tab 内容重复（节目区块被整段捕获两次）及宣传文案混入**问题，属后续节目清理候选问题（详见 §10 结论与边界说明）。
>
> 需规避表述风险：程序非空 28/28 仅表示**覆盖率 100%**，不表示 28/28 均干净无噪声。

### 5.3 music_scope 分布
| scope | S6 绝对量 | S6 比例 | S3 对比 |
|---|---|---|---|
| CLASSICAL | 22 | 22/28 = 78.6% | 14/30 = 46.7% |
| NON_CLASSICAL | 3 | 3/28 = 10.7% | 3/30 = 10.0% |
| MIXED | 3 | 3/28 = 10.7% | 3/30 = 10.0% |
| **None** | **0** | **0%** | 10/30 = 33.3% |

### 5.4 data_status（=verification_status）分布
| status | S6 | S3 |
|---|---|---|
| VERIFIED | 28 | 20 |
| NEEDS_CHECK | 0 | 10 |

### 5.5 recommendable
- **22 / 28 = 78.6%**（S3: 14/30 = 46.7%）。
- 交叉核验：recommendable 与 `data_status==VERIFIED AND music_scope==CLASSICAL` 规则完全一致（0 误匹配）——`pipeline/recommend.py` 未修改。

## 6. 与 S3 基线比较（绝对量 + 比例双报，数据量 30 vs 28 快照漂移已在方案预案内）

| 指标 | S3 (n=30) | S6 (n=28) | 变化 |
|---|---|---|---|
| program 非空 | 15 (50.0%) | **28 (100.0%)** | 比例 +50.0pp |
| music_scope CLASSICAL | 14 (46.7%) | **22 (78.6%)** | 比例 +31.9pp |
| music_scope None | 10 (33.3%) | **0 (0%)** | 归零 |
| data_status VERIFIED | 20 (66.7%) | **28 (100%)** | +33.3pp |
| data_status NEEDS_CHECK | 10 (33.3%) | **0 (0%)** | 归零 |
| recommendable | 14 (46.7%) | **22 (78.6%)** | 比例 +31.9pp |

> 因为 S3 与 S6 首页快照选取不同（30 vs 28 场），**不按绝对量直接对比**，按比例衡量。比例全面上升，方向与 S4 §5.5 对 H1 修复的预判一致（预计 ~10 场 NEEDS_CHECK 转 CLASSICAL 进推荐）。

## 7. S5 节目提取修复的实际效果（核心评估）

目标事件（SZSO 乐季，S3 中 `program=None` / NEEDS_CHECK 者）在 S6 全部**恢复真实节目单**并转为 CLASSICAL/VERIFIED/recommendable：

| 场次 | 日期 | S6 music_scope/data_status | program 恢复佐证 |
|---|---|---|---|
| 深圳交响乐团乐季——海之交响 | 2026-11-27 | CLASSICAL / VERIFIED / rec | `艾尔玛·兰普森：《海之交响 I 》…德彪西：《大海》Ⅰ.在海上—黎明到正午 Ⅱ.浪的嬉戏 Ⅲ.风与海的对话`（与 S5 fixture 逐字一致） |
| 深圳交响乐团乐季——布鲁克纳的浪漫 | 2026-12-11 | CLASSICAL / VERIFIED / rec | 节目单恢复 |
| 深圳交响乐团乐季——醇享勃兰登堡 | 2026-12-18 | CLASSICAL / VERIFIED / rec | 节目单恢复 |
| “喜乐会”十九周年 纪念莫扎特诞辰270周年 | 2026-12-05 | CLASSICAL / VERIFIED / rec | 节目单恢复（S3 原 program=None） |
| 深圳交响乐团乐季——庄严巨制 | 2027-03-05 | CLASSICAL / VERIFIED / rec | 节目单恢复 |
| 深圳交响乐团乐季——命运的抉择 | 2027-03-12 | CLASSICAL / VERIFIED / rec | 节目单恢复 |
| 深圳交响乐团乐季——三生万物 | 2027-03-28 | CLASSICAL / VERIFIED / rec | 节目单恢复 |
| 深圳交响乐团乐季——乐圣与师徒 | 2027-04-09 | CLASSICAL / VERIFIED / rec | 节目单恢复 |
| 深圳交响乐团乐季——峰弦指上 | 2027-04-23 | CLASSICAL / VERIFIED / rec | 节目单恢复 |
| 深圳交响乐团乐季——法兰西绮梦 | 2027-05-07 | CLASSICAL / VERIFIED / rec | 节目单恢复 |
| 深圳交响乐团乐季——英伦之谜 | 2027-05-21 | CLASSICAL / VERIFIED / rec | 节目单恢复 |
| 深圳交响乐团乐季——琴歌共舞 | 2027-06-11 | CLASSICAL / VERIFIED / rec | 节目单恢复 |
| 深圳交响乐团乐季闭幕：布鲁克纳的丰碑 | 2027-07-09 | CLASSICAL / VERIFIED / rec | 节目单恢复 |

其余 recommendable CLASSICAL 事件（管风琴之夜、卡蒂雅、从莫扎特到拉赫玛尼诺夫、翩跹琴舞、拉赫林 I/II/III、意大利爱乐、圣彼得堡爱乐等）均 program 非空、VERIFIED；其中意大利爱乐（12-27）program 尾含 `注：曲目与顺序以当日演出为准！` 噪声（见 §5.2b），但不影响其真实曲目可读性与 CLASSICAL 判定。

**明确结论**：S5 `_program` 修复（冒号变体 + 多 `<strong>` 捕获边界 + 占位/资金来源句清洗）在真实采集数据上生效——`program` 非空率 50%→100%，SZSO 乐季 None→CLASSICAL 完全消除，NEEDS_CHECK 级联归零。**由 `classify()` / 字段完整性 / 推荐规则各自既有逻辑独立判定，本报告未修改任何下游逻辑**（program 恢复 → classify 判 scope → 字段完整性判 VERIFIED → 推荐规则判 recommendable）。

## 8. 合规性

- 仅执行**一次**真实联网采集，无重试。
- 使用全新 `.phase2_s6_run_20261107T192809/` 目录；NDJSON 与 SQLite 均写入该目录。
- 未覆盖/删除/清理 S3 或任何既有数据（S3 SHA 复核不变）。
- 未修改任何 Python 代码、测试、Event Schema、Frozen Core、分类或推荐逻辑。
- 未新增脚本/抽象层/保护机制；未扩充分离 div 等解析逻辑。
- 本报告为新增审计文档，**不修改**其他文档。

## 9. 数据质量限制（如实报告）

- **`DISCOVERY=PARTIAL` 不变**：28 场为首页精选送达，非全馆 index（与 S3/S4 一致）。
- **快照漂移**：28 vs 30 场因站点内容/选取变化，跨天会漂移；本单轮仅代表 2026-11-07 时点。
- **ticket_status 仍 UNKNOWN**（szyyt 预期限制，不在本次范围）。
- **分离兄弟 div 模板（S5 §10.1）**：本真实 run 中未观察到该模板的场次进入推荐缺口；S5 已知限制不变，未在本轮扩充解析范围。

## 10. 最终结论

**PASS_WITH_CONCERNS** — S5 节目提取修复经真实联网采集实证有效，且满足全部验收判据：
- 链路三项判据：replay=complete、corrupted=0、events(28)>0 ✅
- 存在 SZSO 真实场次 program 从 None → 非空恢复（海之交响等 13+ 场）✅
- recommendable 比例相对 S3 无下降（46.7%→78.6%）且恢复场次如实转 CLASSICAL/VERIFIED ✅
- 未要求推荐数量必须增加；实际增加（比例 +31.9pp）作为修复正向佐证，非验收硬性前提

**关于程序提取噪声（§5.2b）的明确定性：**
- 本报告**不将 S6 描述为"28/28 完整且干净地提取"**。正确表述为：程序覆盖率 100%、真实曲目提取覆盖率 100%、纯错误提取率 0%、存在噪声的记录比例 14.3%。
- 席夫爵士 I/II（01-30 / 01-31）的两条记录暴露了**双 Tab 内容重复**及**宣传文案混入**问题（同一节目区块被整段捕获两次 + 混入 `享誉世界的钢琴家…之一；` 宣传句），**为后续程序清理候选问题**，不在本次 S6 验收范围内解决。
- **因果关系边界（不得直接归罪 S5 正则）**：现有证据**不足以断言**上述噪声全部由 S5 `_program` 正则修改引入。部分噪声（如 `曲目与顺序以当日演出为准！` / `注：曲目与顺序以当日演出为准！` / `曲目以现场演出为准`）为 S5 清洗正则**未覆盖的占位措辞变体**（S5 正则按 `曲目以演出…为准` 目标串清洗，未命中这些改写措辞），属既有模板措辞差异，**不应直接认定为 S5 回归**。席夫双 Tab 重复的根因（捕获边界跨越多个节目 tab）与 S5 改动的关系亦需进一步证据，本报告不预设结论。
- 上述噪声均为**非曲目干扰文本**，不影响各场次真实曲目的可读性与 classify 判定的正确性；本报告据实分层报告，不掩盖、不扩大。

**合规性重申：** 本次修订仅修改本 S6 审计报告；未修改 `sources/szyyt.py`、测试、SQLite、NDJSON、Frozen Core 或其他报告；未重新采集、未重建数据库、未扩大审计范围。**不自行宣布 S5 冻结、不启动 H1、不继续其他任务。**

**完成。** S6 数据与审计报告（本最小修订版）交付，待 ChatGPT 独立复核及负责人最终验收。
