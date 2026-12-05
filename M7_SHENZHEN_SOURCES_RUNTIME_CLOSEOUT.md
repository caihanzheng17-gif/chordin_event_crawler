# M7_SHENZHEN_SOURCES_RUNTIME_CLOSEOUT — 深圳来源 Runtime 收尾与收敛

- 日期: 2026-12-04（`Asia/Shanghai`）
- 范围: SZDJY 真实运行重试（A）+ 深圳来源收敛（B）
- 性质: **只读 + 隔离**，非代码开发、非正式发布授权
- 边界遵守: 未重复开发既有 Adapter；未改 `current_run.json`；未正式发布；未改 Frozen Core；未做大规模网络排查。

---

## 0. 最终状态

| Part | 结果 |
|---|---|
| **A. SZDJY 真实运行** | **失败（WinError 10061）→ 已如实记录错误阶段与结果，停止重试。** Runtime 正确走 State-A full_failure、诚实 0 事件。单次只读连通性探测证明为**间歇性拒绝**（DNS/TCP443/TLSv1.3 即时均通），非 Runtime 缺陷。 |
| **B. 深圳来源收敛** | 收敛完成（§B）。正式交付 3 源；隔离验证 2 项；持续观察 1 源；场馆证据核对完成。**零代码改动、零发布。** |

---

# A. SZDJY 真实运行重试

## A.1 背景
前一工作日（2026-12-03）SZDJY 真实运行**连通成功但 ok_zero**（Scenario C：源端乐团演出列表页为空），UTM WinError 10061 一度解除。
本任务要求对 10061 再做**一次**真实运行重试。

## A.2 本次执行（2026-12-04，单次）
```
RUNDIR = ._m7_szdjy_closeout/run
python scripts/run_szdjy.py \
  --audit-dir ._m7_szdjy_closeout/run/audit \
  --out       ._m7_szdjy_closeout/run/szdjy_closeout.sqlite \
  --today     2026-12-04
```
结果（`run_console.txt` + NDJSON）：
```
RUN_ERROR  : request failed for https://www.szdjy.net/index.php?m=content&c=index&a=lists&catid=236:
             <urlopen error [WinError 10061] 由于目标计算机积极拒绝，无法连接。>
TERMINATION: state-A full_failure -> complete(0 events)
EVENT_BUILD: FAILED
RUN_ID     : 51e12c1525b740baa2343686fb1a3b29
NDJSON     : audit/szdjy-51e12c1525b740baa2343686fb1a3b29.ndjson
  {"status":"STARTED","type":"run_header"}
  {"events_emitted":0,"outcome":"full_failure","page_errors":1,...}
```

## A.3 错误阶段与结果记录（按要求，不复刻）
- **错误阶段**：Route-A **Discovery fetch**（`lists?catid=236` 乐团演出列表页）——是整链第一跳网络请求。
- **错误类型**：`WinError 10061`（目标主动拒绝连接），非 DNS/TLS/HTTP-status 类错误 → 属连接层被拒。
- **Runtime 行为（正确）**：按三态终止协议走 `State A full_failure`，events=0，audit header+meta 完整记录
  `outcome=full_failure, page_errors=1`，未伪造任何事件、未写伪 ON_SALE。
- **单次只读连通性定性**（非大规模排查；仅 1 次 TCP/TLS 探测，不重试采集）：
  ```
  DNS     : 111.230.87.17        OK
  TCP 443 : OK
  TLS     : OK TLSv1.3
  ```
  → 采集瞬间连接被拒，但随后直连 `www.szdjy.net:443` 三层全通 → **间歇性/瞬时拒绝**，
  与 12-02→12-03「10061 瞬断—解除—再现」模式一致。为源端网络抖动，非 Adapter/Runtime 缺陷。

## A.4 停止重试 + 后续
- 按任务指令：失败后**停止重试**，不再发起第二次真实采集。
- 因采集失败未产生事件，A 部分「核对真实事件/source_url/隔离投影」不适用（无新事件可核对）。
- 未重复离线测试（遵守边界）；未改任何代码；未改 current_run；未发布。

---

# B. 深圳来源收敛

## B.1 纳入的既有成果
| 编号 | 成果 | 来源产物 |
|---|---|---|
| 1 | SZYYT 增量交付准备结果 | `._m7_szyyt_formal_incremental_prep/`（含 Task G 批 `8aec2ec`，28 事件） |
| 2 | Verbier 27 场隔离投影 | `._m7_vbs_m4single/` + `._m7_vbs_m4combined/`（`verbier_festival-71654d…`，27 场） |
| 3 | SZDJY 本次真实运行结果 | `._m7_szdjy_closeout/run/`（本任务 A 部分，失败） |

## B.2 来源分类清单
### ① 正式交付（已入链，`20261201-201121-900717` 深圳 32 条 recommendable）
| 来源 | 条数 | 状态明细 | 备注 |
|---|---|---|---|
| **szyyt（深圳音乐厅）** | 24 | INCLUDED 10 / OW 14，全在 深圳音乐厅（二楼演奏大厅×…/演奏大厅/五楼小剧场） | 第一方官方，含深圳交响乐团乐季、中外艺术精品季等；source_url 全 `www.szyyt.com/performance/show_*.html` |
| **szso（深圳交响乐团）** | 6 | 全在 深圳音乐厅（海之交响/布鲁克纳的浪漫/拉赫林的疯狂一日 I·II·III） | 与 szyyt 同场重复显示（见 B.4） |
| **szbo（深圳滨海艺术中心）** | 2 | 魔笛（歌剧厅）/ 张楚晗（多功能厅） | venue=深圳滨海艺术中心（含多功能厅变体） |

- 32/32 **source_url 非空**（0 空）；票态/状态各源既知（szyyt 多数 ON_SALE；szso/szbo 见交付）。
- **szdjy 不在正式交付**（Runtime READY 但真实候选 0）。

### ② 隔离验证（已就绪，未发布）
| 来源 | 内容 | 状态 |
|---|---|---|
| **szyyt 增量批（Task G）** | RUN `8aec2ec`，28 事件，21 recommendable（单源 8 INCLUDED / 13 OW）；合并投影 12 runs/638 obs/578 proj/**102 行**，fid_groups=7，conflicts={} | **READY_FOR_DP_REVIEW**（合并投影非替换，防首页轮换失卡）；未发布 |
| **Verbier 27 场** | 2027-02-09~18 深圳驻场 27 场，全进投影但 **0 recommendable**（英文节目→恒 music_scope=None→NEEDS_CHECK，不进推荐） | 隔离验证；合并投影 11 runs/620 obs/583 proj/96 行，fid_groups=7，conflicts={}；未发布 |

- Task G 关键新增（source_url=OK）：**BBC 威尔士 01-01（INCLUDED/VERIFIED/ticket UNKNOWN）**、
  新西伯利亚 12-30（INCLUDED）、谭盾指挥 01-22（OW）。

### ③ 持续观察（Runtime 就绪 / 源端待机）
| 来源 | 状态 |
|---|---|
| **szdjy（深圳大剧院）** | Runtime 接线完成；真实候选 0（列表页空 12-03 + 今日 10061 间歇）。详见 A 部分。 |
| gd_whly / 省厅审批 / 广州审批 | DEFER（历史结论，非深圳首方）；持续观察但不生产 Adapter。 |

## B.3 场馆证据核对（深圳音乐厅、安托山公共文化中心音乐厅等）
对**正式交付 + 两个隔离投影**在场馆/厅维度交叉核对：

| 场馆 | 覆盖来源 | 证据 |
|---|---|---|
| **深圳音乐厅** | **szyyt（第一方官方）+ szso + Verbier（2027-02 驻场 21 场 = 演奏大厅 18 + 小剧场 3）** | 三独立信号汇聚。交付内已有 szyyt/szso 场次证实该场馆窗内活跃；Verbier 2027-02 逐场具名 演奏大厅/小剧场。szyyt 官方厅名用 演奏大厅 / 二楼演奏大厅 / 五楼小剧场。 |
| **安托山公共文化中心音乐厅** | **仅 Verbier 5 场**：02-11 Lugansky、02-13 Debargue、02-14 Denk、02-15 Rudenko、02-17 Mischa Maisky | **SZYYT 不覆盖、szbo/szso 不覆盖**。国内第一方可及官方源当前无此场馆接入——该场馆只经 Verbier 2027-02 驻场场次给未来线索（公告文的「5 安托山」与具体 5 场完全对齐，见 `M7_SHENZHEN_WU_VERBIER_EVIDENCE_FOLLOWUP`）。 |
| 深圳滨海艺术中心（歌剧厅/多功能厅） | szbo | 交付内 2 条 recommendable（1 歌剧厅 + 1 多功能厅）。 |
| venue=None（盲盒） | Verbier 1 场（2027-02-14 22:30 Valentine’s Concert） | 源端未提供场馆字段，如实保留 None，未猜测；公告「22 深圳音乐厅」= 21 具名 + 此盲盒，盲盒场馆未被具体页证实（对齐既有 followup §3.2 证据缺口）。 |

**场馆别名分歧（非缺陷，记录）**：深圳音乐厅的厅名在 szyyt（`二楼演奏大厅`/`演奏大厅`/`五楼小剧场`）与
Verbier（`演奏大厅`/`小剧场`）间不一致——即既有 `_HALL_ALIASES` 缺省清单；影响跨源同场精确匹配，不影响本收敛结论
（跨源去重由 F-id 精确分组，见 B.4）。

## B.4 跨源重复与分组（深圳）
- **cross_source_fid_groups 在所有候选投影中稳定 = 7**（交付 7 / SZYYT prep 7 / Verbier combined 7 / BMH prep 7）——
  **Verbier（0 组）与 SZYYT Task G 均未引入新的深圳跨源 same-event 合并风险。**
- 既知展示层重复（未自动合并，符合「展示层 ≠ 权威层」契约）：`海之交响`(11-27)、`布鲁克纳的浪漫`(12-11)、
  `拉赫林的疯狂一日 I·II·III`(01-09) 在 szyyt 与 szso 各显一行。
- 安托山 5 场与深圳音乐厅 21 场（含 1 无场馆盲盒）在 Verbier 内 F-id 各异（不同 venue/厅/时），无同场冲突。
- 佐证缺口（对齐既有 followup）：深圳音乐厅 szyyt 官网 Discovery 卡片面**当前未挂出** 2027-02-09..18 Verbier 场次
  → 暂无 Verbier 与 szyyt 的同场跨源候选，也暂无以 szyyt 佐证 Verbier 第二信号的互证场次。

---

## 5. 边界遵守清单
- [x] 不重复开发既有 Adapter（SZDJY/SZYYT/Verbier 均为既有运行时，零新代码）。
- [x] 不修改 `current_run.json`（仍 `20261201-201121-900717`）、不发布正式交付。
- [x] 不修改 Frozen Core（pipeline/models/identity/dedup/recommend 零改动）。
- [x] SZDJY 失败后**停止重试**（仅一次真实运行 + 一次只读连通探测）。
- [x] 未做大规模网络排查（单点探测定性）。
- [x] 未重复离线测试（遵守 SZDJY 边界）。

## 6. 遗留 / 建议（供决策，非本任务执行）
1. **安托山公共文化中心音乐厅无国内第一方源**：若未来需该场馆专项覆盖，需另行立项（如场馆官网/官方审批），
   当前仅 Verbier 2027-02 提供线索；产品可裁决是否值得。
2. **SZDJY 源端间歇 10061**：建议将其列为「可休眠观察源」——每次真实运行仅一次、失败即停，避免反复尝试；
   源列表长期为空 + 间歇拒绝 → 若非专项立项，不推进其入正式交付。
3. **Verbier 0 推荐是设计使然**（英文→恒 NEEDS_CHECK），保持不入推荐；其价值=**安托山/深圳音乐厅 2027-02 驻场线索**，
   与跨源竞品观察（本轮已纳入）。
4. **SZYYT 增量批 READY_FOR_DP_REVIEW**：正式纳入交付待总控按既有增量先例授权（live today 重投影 + 切指针）。

## 7. 执行者独立自审结论
- A 部分：真实运行**失败如实记录**（阶段=Discovery fetch、类型=10061、outcome=full_failure、页错=1、事件=0），
  未伪造成功、未用 fixture 冒充、未反复重试；单次连通定性佐证为间歇拒绝而非 Runtime 缺陷。
- B 部分：三份既有成果已纳入；深圳三类来源（正式交付/隔离验证/持续观察）分类明确；场馆证据基于**真实 NDJSON 逐场字段**
  （Verbier 27 场 venue/hall 全列出、SZYYT 28 场 venue 全列出）核对，非推断。
- 关键结论：**安托山公共文化中心音乐厅 = 仅 Verbier 提供**（SZYYT 不覆盖）——这是场馆覆盖的客观缺口；
  cross_source_fid_groups 稳定 7 证明无新增深圳跨源合并风险。
- 场馆计数与同日既有 `M7_SHENZHEN_WU_VERBIER_EVIDENCE_FOLLOWUP`（21+5+1）交叉对齐一致，并沿用其「盲盒场馆未证实 / szyyt 未挂 2027-02 Verbier 场次」的既证缺口，未重复取证。
- 全流程零代码、零发布；current_run 未动；边界全遵守。

## 附 2. 关联既有报告
- `M7_SHENZHEN_WU_VERBIER_EVIDENCE_FOLLOWUP.md`（本日既有只读核验：Wu×Verbier 公告→具体场次，21+5+1 场馆分布、dispatch 未接线、盲盒未证实）。

## 附：本次隔离产物
```
._m7_szdjy_closeout/run/
├── run_console.txt                      # 运行控制台（RUN_ERROR / TERMINATION 实录）
├── audit/szdjy-51e12c…ndjson            # full_failure 审计证据（outcome/page_errors/0 事件）
└── szdjy_closeout.sqlite                # 空 rebuild（0 events，如实）
```
（B 部分引用既有产物：`._m7_szyyt_formal_incremental_prep/`、`._m7_g_task_g/`、`._m7_vbs_m4single|m4combined/`，均未改动。）
