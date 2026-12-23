# M7_BEIJING_CLASSICAL_CANDIDATE_FORMAL_STATUS_TRANSITION

**任务类型**：正式状态变更（受控独立增量交付）
**执行者**：状态变更 Agent（在 DP `20261204-233607-566610` 新基线上独立执行）
**新正式基线**：DP `20261204-233607-566610`（BMH re-delivery，ChatGPT 验收）
**发布 live today**：2026-12-04

---

## 最终状态：`FORMAL_DELIVERY_PUBLISHED`

三条 `CONFIRMED_CLASSICAL` 北京候选已被正式提升为 `music_scope=CLASSICAL` + `data_status=VERIFIED`，并以独立增量 delivery 发布（delivery_id **`20261205-000236-656409`**），指针已原子切换。未修改任何 Frozen Core、推荐闸门、Event 身份规则；未自动合并任何跨源 Event；历史归档全部保留。

---

## 0. 执行摘要

- **新交付**：`M4_S3_RUNS/20261205-000236-656409/`（13 输入，派生副本基于 DP 新基线）。
- **目标**：BMH `0657d77ad1d46068` / `81e69f3fcae92663`、NCPA `4b72d73821e58a51` 三条，仅改 `music_scope` + `data_status` 两字段（原子、一致）。
- **排除**：`c9b8146e999c82c4`（Philharmonix）保持 NEEDS_CHECK/None，不入古典推荐。
- **推荐影响（在 DP 实际新基线上重算）**：recommendable 104→107（+3）；INCLUDED 54→57（+3）；OUTSIDE_WINDOW 50→50（0）；on_sale 15→17（+2）。
- **方法**：M6 NCPA 派生修正副本 + 冻结 `publish_m4_s3_current.publish(inputs, today)` 接缝；原始 NDJSON 不可变；仅派生副本进入发布。

---

## 1. DP 新正式基线（更新于本任务执行前读取）

`read_m4_s3_current` 前指针 = `20261204-233607-566610`。其归档 manifest：

| 项 | 值 |
|---|---|
| delivery_id | 20261204-233607-566610 |
| local_today | 2026-12-04 |
| 输入 | 13（含 BMH 旧 `f889` 批次 + 新 `c165` 重采集批次，latest-wins） |
| runs_rebuilt / observations / projected | 13 / 647 / 582 |
| recommendable_rows | 104 |
| INCLUDED / OUTSIDE_WINDOW | 54 / 50 |
| on_sale_subset | 15 |
| cross_source_fid_groups | 7 |
| run_id_conflicts | {} |
| rebuild | PASS |

DP 新基线由隔离 rebuild（本任务 `verify_status_projection.py`）1:1 复现（104/54/50/15），证明后续 Delta 以该真实基线为唯一基准，**未套用旧基线/隔离 stand-in 数字**。

---

## 2. 三条 Event 变更前后字段

均为 `event_json` 内仅改两字段；其余（event_id、date、time、city、venue、venue_hall、event_name、program、performers、ticket_status、ticket_price、source_url、event_status）逐字节保留。

| Event ID | 来源 | 场次 | music_scope 前→后 | data_status 前→后 |
|---|---|---|---|---|
| `0657d77ad1d46068` | BMH | 2026-12-31 22:30 凯旋之夜 | None → **CLASSICAL** | NEEDS_CHECK → **VERIFIED** |
| `81e69f3fcae92663` | BMH | 2026-12-31 19:30 拉德斯基进行时 | None → **CLASSICAL** | NEEDS_CHECK → **VERIFIED** |
| `4b72d73821e58a51` | NCPA | 2026-12-21 19:30 北京交响乐团音乐会 | None → **CLASSICAL** | NEEDS_CHECK → **VERIFIED** |

变更后投影（正式交付 CSV 内）实字段：

| Event ID | scope | status | ticket | price | saleable | source_url |
|---|---|---|---|---|---|---|
| 0657d77a | CLASSICAL | VERIFIED | **ON_SALE** | **¥180–2027** | True | `…/ycgpxq.shtml?type=pc&projectId=240947001&eventId=290841445` |
| 81e69f3f | CLASSICAL | VERIFIED | **ON_SALE** | **¥180–2027** | True | `…/ycgpxq.shtml?type=pc&projectId=240870038&eventId=290868340` |
| 4b72d738 | CLASSICAL | VERIFIED | **UNKNOWN** | None(`''`) | False | `https://www.chncpa.org/ycgp_220/` |

- **BMH 票态/价格保持不变**：ON_SALE / `¥180–2027`。
- **NCPA ticket UNKNOWN 保持 UNKNOWN**（未改），price 为空（源端如实）。
- **BMH source_url 保留 DP 新基线的真实逐场链接**（projectId/eventId 与 DP 证据一致）。

---

## 3. 派生副本与变更记录

- **持久派生目录**：`. _m7_bj_status_transition_run_final/`（13 个派生 NDJSON，均基于 DP `20261204-233607-566610/inputs` 生成；原始文件未动）。
- **驱动**：`m7_bj_status_transition_driver.py`（本任务新增，一次性派生 + 冻结 publish 接缝；带 `--dry-run` 安全模式与缺目标中止）。
- **变更记录**（每个目标的容器与字段前后）：
  - BMH 两目标出现在 **两个派生流**（`_____-c165…` 权威重采集 + `_____-f889…` 旧批次）；两处均提升为 CLASSICAL/VERIFIED。投影 latest-wins（observed_at）取 `c165` 权威流 → 携带真实 source_url 的正确事件胜出。
  - NCPA 目标仅 `NCPA-4825e694…` 单流提升。
- **字段级 diff（verify_status_diff.py）**：对 13 个派生流逐行对照原始，结果 **PASS**——仅 3 个目标 Event 的 2 个字段变化（`c165`/`f889` 各 2 行、`NCPA` 1 行），其余所有文件与字段 byte-identical，**无任何非目标变化**。

---

## 4. 隔离验证结果（DP 实际新基线上重算）

隔离 rebuild + 推荐投影（`verify_status_projection.py`，today=2026-12-04）：

| 指标 | DP 基线 | 状态变更后 | Δ |
|---|---|---|---|
| recommendable_rows | 104 | **107** | **+3** |
| INCLUDED | 54 | **57** | **+3** |
| OUTSIDE_WINDOW | 50 | 50 | 0 |
| on_sale_subset | 15 | **17** | **+2** |
| runs / obs / projected | 13 / 647 / 582 | 13 / 647 / 582 | 0 |
| cross_source_fid_groups | 7 | 7 | 0 |

- 目标三条在派生投影中均为 **INCLUDED / CLASSICAL / VERIFIED**。
- **无跨源自动合并**：三条各仅存在于单一来源权威流；对 2026-12-21 与 12-31 北京投影逐条枚举无他源同场；`cross_source_fid_groups=7` 不变。
- **无新增重复 F-id**：派生投影中每条目标恰好一个事件。
- **Philharmonix `c9b8146e` 仍排除**：投影中 `None/NEEDS_CHECK/rec=False`，不入推荐。
- **推荐单项抽查**：新交付 CSV 无 Philharmonix 行（grep 0 命中）。

---

## 5. 正式发布结果

- **delivery_id**：`20261205-000236-656409`
- **current_run.json**（已原子切换）：
  ```json
  {
    "delivery_id": "20261205-000236-656409",
    "generated_at": "2026-12-05T00:02:37+08:00",
    "local_today": "2026-12-04",
    "window_days": 30,
    "csv_path": "M4_S3_RUNS/20261205-000236-656409/m4_s3_recommendations.csv",
    "manifest_path": "M4_S3_RUNS/20261205-000236-656409/m4_s3_manifest.json",
    "inputs_dir": "M4_S3_RUNS/20261205-000236-656409/inputs"
  }
  ```
- **manifest（新交付）**：rebuild=PASS；13 runs / 647 obs / 582 proj；recommendable=**107**；INCLUDED=**57** / OUTSIDE_WINDOW=50；on_sale_subset=**17**；cross_source_fid_groups=7；run_id_conflicts={}；warnings=[]。
- **正式 M4 read path**：`read_m4_s3_current` → `status=OK`，`delivery_id=20261205-000236-656409`，rows=107，`on_sale_observed=17` = `pipeline_on_sale=17`（读路径完整性一致）。三条目标均 CLASSICAL/VERIFIED/INCLUDED。
- **无重复 F-id**：107 行 107 唯一 event_id；三条目标各恰 1 次。

---

## 6. 回归测试

- **新增专项** `test_m7_bj_status_transition_driver.py`：4 用例全过（恰 3 目标提升、仅两字段变、非目标流不动、缺目标中止）。
- **相关链** `test_m4_s4_s1_publish` / `test_m4_s3_recommendation_filter` / `test_m4_s2_read_path` / `test_recommend` / `test_m7_bj_status_transition_driver` / `test_m4_s4_s2_read_current`：68 passed / 1 failed / 1 skipped。
- **既知失败（范围外、非本次引入）**：`test_m4_s4_s2_read_current::test_success_via_frozen_publisher` 失败于 `assert 0 == 1`。根因=该测试以 `today=None`（=机器当前真实日期 2026-12-04）对固定 past fixture（事件日期 2026-11-17）跑冻结发布，事件滑出窗口 → `pipeline_on_sale` 变 0。这是**时间驱动既有失败**（与历史多期基线"1 既有 frozen_publisher 失败"一致），与本次新增的纯派生/驱动文件无关；本任务不修改 Frozen/推荐闸门（§九红线），故不修。
- **零既有文件改动**：本任务仅新增 `m7_bj_status_transition_driver.py`、`verify_status_diff.py`、`verify_status_projection.py`、`tests/m6/beijing/test_m7_bj_status_transition_driver.py`（全部为派生/验证/测试 artifact），未改任何生产源码。

---

## 7. current_run 指针状态

- 发布前：`20261204-233607-566610`（DP BMH 基线）。
- 发布后：`20261205-000236-656409`（本状态变更交付）。
- **历史归档全保留**：`20261205-000236-656409`（新）、`20261204-233607-566610`（DP）、`20261204-161151-474484`、`20261201-201121-900717` 均存在且不可变。
- 本次为独立增量发布，与 DP 的 BMH re-delivery 两次变更**可追溯、可归因、可回滚**（DP 交付作为历史基线完好保留；本交付仅在其上追加 3 条状态提升）。

---

## 8. 约束遵循确认

- ✅ 未与 DP 并发修改 `current_run.json`（等 DP 报告 FORMAL_DELIVERY_PUBLISHED 后才在其基线上执行）。
- ✅ 未覆盖 DP 新基线（DP `20261204-233607-566610` 保留为归档）。
- ✅ 未把状态调整混进 DP 的 BMH 发布（本任务独立 delivery）。
- ✅ 未自动合并跨源 Event（无跨源 F-id 组变化，无合并）。
- ✅ 未把 Philharmonix 加入古典推荐（保持排除）。
- ✅ 未修改未授权字段（仅 3 目标 × `music_scope`+`data_status`）。
- ✅ 未绕过执行环境安全门禁（发布走冻结 `publish()` 接缝 + 原子指针交换；安全分类器正常批准）。

---

## 9. 结论

三条目标已正式发布为 `CLASSICAL`+`VERIFIED` 并进入推荐；在 DP 实际新基线（`20261204-233607-566610`）上重算的推荐指标为 recommendable **104→107**、INCLUDED **54→57**、OUTSIDE_WINDOW **50→50**、on_sale **15→17**（+3/+3/+2），与派生投影完全一致。NCPA ticket UNKNOWN、BMH ON_SALE+价格、BMH 真实 source_url 均保留；Philharmonix 排除；无重复 F-id；无跨源合并；历史归档全保留；正式 read path 返回 OK。

**最终状态：`FORMAL_DELIVERY_PUBLISHED`**

*本任务已完成并停止，等待 ChatGPT 统一验收。*
