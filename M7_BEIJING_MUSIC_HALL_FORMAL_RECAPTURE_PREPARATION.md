# M7_BEIJING_MUSIC_HALL_FORMAL_RECAPTURE_PREPARATION — 北京音乐厅正式重采集准备与隔离验收

- 日期: 2026-12-04（`Asia/Shanghai`）
- 前置: 已验收 `M7_BEIJING_MUSIC_HALL_SOURCE_URL_REPAIR`（根因=2026-11-22 旧观察 source_url 为空，非代码缺陷；Adapter 已正确）
- 性质: **正式重采集准备 + 隔离验收，非代码修复、非正式发布授权**
- 隔离产物: `._m7_bmh_recapture_prep/`（recapture_audit / isolated_inputs / isolated_proj / merged.sqlite / 驱动脚本）
- 边界遵守: 未改 Frozen Core；未改其他来源 Adapter；未改正式交付目录/历史归档/`current_run.json`；
  未运行 publish；未更新正式指针；未改推荐规则/身份/去重。

---

## 0. 最终状态

**`READY_FOR_FORMAL_DELIVERY`** — 隔离验收通过，具备正式交付条件；**仍须总控另行授权后才发布**。

附注（非阻塞已知项，按要求逐项列明，见 §8）：
1. 三条指定 event_id 中，`ff6f2b1227e49a94`（12-19）已重采集获得真实 URL；`f0593a0a0d22d76d`（11-22）与
   `5afc121c5f5350fe`（11-28）为**已过去场次，实时源已不可再采集**，如实保留为空 URL，**未用其他场次代替**。
2. 正式重新发布若用实时 today（2026-12-04），推荐窗口将前移（本隔离验收用 2026-11-27 作苹果对苹果对比）。

---

## 1. 正式输入清单与保留策略

### 1.1 当前正式交付（`20261201-201121-900717`）输入清单（11 条）
| # | source | 输入 | 保留 |
|---|---|---|---|
| 1 | SHOAC | `.m7_shoac_integrate_run_20261126_221719/inputs/SHOAC-…d1aef…` | **全保留** |
| 2 | meet-in-shanghai | `.m6_leyou_detail_formal_20261127/audit/meet-in-shanghai-…841f4…` | **全保留** |
| 3 | anticket | `.m7_anticket_integrate_20261127/inputs/anticket-…e5cde…` | **全保留** |
| 4 | 上海音乐厅 | `m4_s5_s1_root_sIVxcE/...20261124.../inputs/_____-ca042f…` | **全保留** |
| 5 | 北京音乐厅（旧） | `m4_s5_s1_root_sIVxcE/...20261124.../inputs/_____-f88936…` | **全保留**（见1.3 合并策略） |
| 6 | NCPA | `m4_s5_s1_root_sIVxcE/...20261124.../inputs/NCPA-…4825e6…` | **全保留** |
| 7 | szbo | `...inputs/szbo-…6a33e1…` | **全保留** |
| 8 | szso | `...inputs/szso-…d8e546…` | **全保留** |
| 9 | szyyt | `...inputs/szyyt-…e52edf…` | **全保留** |
| 10 | szyyt | `...inputs/szyyt-…fee84d…` | **全保留** |
| 11 | cnso | `._m7_cnso_schedule_runtime_verify/real-audit/cnso-…7a21c6…` | **全保留** |

### 1.2 历史北京音乐厅采集记录
正式交付中的北京音乐厅输入为 `_____-f8893688...ndjson`（run `f8893688...`，`run_started_at=2026-11-22T16:04:46`，
旧 Adapter 构建，**该批 7 条 event_json.source_url 全空**）。这些历史观察需要保留，因为它们承载两条已过去、
实时源不可再采集的场次（11-22、11-28）。

### 1.3 保留/合并策略（对齐 M7 SZYYT 正式增量交付先例：「合并投影，非替换」）
- **全部 10 条非北京音乐厅历史输入原样保留**，一个不动。
- 北京音乐厅**不替换、而是合并**：旧批 `f889...`（保留 11-22/11-28 过去场次）**+** 新实时重采集批次 `c165...`（见 §2）。
- `sqlite_store._project_events` 按 `(event_id, observed_at, run_id, seq)` 三序取最新：
  相同 F-id 的 12 月场次（12-18/12-19/12-26/12-31×2）自动以**新重采集观察**（含 source_url）覆盖；
  仅存在于旧批的过去场次（11-22/11-28）保留旧观察。
- 两个北京音乐厅 run_id（`f889...` / `c165...`）互异 → **无 run_id 冲突**。

---

## 2. 新采集批次及运行结果

用**当前（已正确）Adapter + 真实 Runtime**（`scripts/run_beijing_music_hall.py`，BJ-SH-S5-2）实时重采集：

```
--audit-dir ._m7_bmh_recapture_prep/recapture_audit --out recapture.sqlite --today 2026-12-04
RUN_ID: c165c5a8fee54bd994b124ecbfc04d65
MONTHS: 2026-12, 2027-01
EVENTS_RECORDED: 9   REBUILD: runs=1 obs=9 projected=9
```

批次内容（9 事件，全带真实逐场 `ycgpxq.shtml` URL，实测 HTTP 200）：
| event_id | 日期 | 名称 | source_url | price/ticket/status/scope |
|---|---|---|---|---|
| `082468e8…` | 12-10 | 星隅和鸣 - Echo Trio 莫扎特三重奏 | 真实 URL（projectId=241496006） | ¥99–680 / ON_SALE / VERIFIED / CLASSICAL |
| `3cff4313…` | 12-18 | 中交“不朽之爱”陈美安 | 真实 URL（241529012） | ¥80–639 / ON_SALE / NEEDS_CHECK / - |
| `ff6f2b12…` | 12-19 | 乐见古典·盛原勃拉姆斯 | **真实 URL（240317065）** | ¥99–499 / ON_SALE / VERIFIED / CLASSICAL |
| `b02e98fc…` | 12-26 | 中交 2027 新年音乐会 | 真实 URL（241567017） | ¥280–880 / ON_SALE / NEEDS_CHECK / - |
| `0657d77a…` | 12-31 | 音乐嘉年华·迎钟声《凯旋之夜》 | 真实 URL（240947001） | ¥180–2027 / ON_SALE / NEEDS_CHECK / - |
| `81e69f3f…` | 12-31 | 音乐嘉年华·《拉德斯基进行时》 | 真实 URL（240870038） | ¥180–2027 / ON_SALE / NEEDS_CHECK / - |
| `95d73cd7…` | 01-01 | 维也纳美泉宫乐团 2027 新年音乐会 | 真实 URL（240317015） | ¥280–5209 / ON_SALE / NEEDS_CHECK / - |
| `a7e2bee5…` | 01-02 | 维也纳美泉宫乐团 2027 新年音乐会 | 真实 URL（242035004） | ¥280–5209 / ON_SALE / NEEDS_CHECK / - |
| `12d74b24…` | 01-08 | 国乐初心·陈雷激师生音乐会 | 真实 URL（241526001） | ¥99–1200 / ON_SALE / VERIFIED / CLASSICAL |

实时存活抽检：`240317065/287387570`、`241529012/293559100`、`241526001/293546003`、`240317015/286913351` 全部 **HTTP 200**。

---

## 3. 三条指定 event_id 的逐条核验

| event_id | 日期 | 结果 | source_url 前→后 | 其他字段 |
|---|---|---|---|---|
| `f0593a0a0d22d76d`（11-22 张楚晗） | 2026-11-22 | **过去场次，实时源不可再采集** | 空 → **空（如实保留）** | ¥99–399 / ON_SALE / VERIFIED / CLASSICAL 不变；OUTSIDE_WINDOW 不变 |
| `5afc121c5f5350fe`（11-28 马魏家） | 2026-11-28 | **过去场次，实时源不可再采集** | 空 → **空（如实保留）** | ¥99–499 / ON_SALE / VERIFIED / CLASSICAL 不变；INCLUDED 不变 |
| `ff6f2b1227e49a94`（12-19 盛原） | 2026-12-19 | **已重采集，获得真实逐场 URL** | 空 → `...?projectId=240317065&eventId=287387570` | ¥99–499 / ON_SALE / VERIFIED / CLASSICAL 全部不变；INCLUDED 不变 |

> 11-22 / 11-28 已过去、实时项目列表不再返回，`build_events` 过去日期门也会过滤，**无法用相同场次重建**；按要求如实记录为空并保留，**未用其他场次代替**。

---

## 4. 隔离 rebuild 与 M4 投影结果

隔离输入集 = 上述 11 条正式输入 **+** 新重采集批次（12 条），用 frozen `run_m4_s3_recommendations.run()`（today=2026-11-27，与交付同锚点、可苹果对苹果）：
```
run_id_conflicts: {}            # 无冲突（两北京音乐厅 run 互异）
runs_rebuilt: 12                # 11 正式 + 1 重采集
observations: 619               # 610 + 9
events_projected: 577           # 573 + 净增
recommendable_rows: 101         # 99 + 2 净增
cross_source_fid_groups: 7      # 不变（无新增跨源 same-event 分组）
status_counts: INCLUDED 62 / OUTSIDE_WINDOW 39   # 61/38 → +1/+1（见 §5 解释）
on_sale_subset_count: 19        # 18 → +1（新 INCLUDED+可售 12-10）
```

重采集合并后、rebuild 层北京音乐厅 11 事件：**9 个带真实 source_url**（obs_run=c165…，obsat=2026-12-04），
**仅 2 个为空**（11-22 f059…、11-28 5afc…，obs_run=f889…，obsat=2026-11-22，过去场次）。

---

## 5. 前后差异及所有异常

对当前正式交付 CSV（99 行）vs 隔离投影 CSV（101 行）逐字段 diff：
- **丢失事件：0** —— 所有既有来源事件全保留，无历史投影丢失。
- **新增事件：2**（均为北京音乐厅重采集净增）：
  - `082468e8…` 12-10 Echo Trio —— INCLUDED，source_url=OK
  - `12d74b24…` 01-08 陈雷激 —— OUTSIDE_WINDOW，source_url=OK
- **公共事件非 source_url 字段变化：0** —— identity/recommendation_status/price/ticket/data_status/music_scope 等全部一致。
- **source_url 变化（仅预期项）**：公共北京音乐厅行中仅 `ff6f2b12…`（12-19）由空变真实 URL；其余 12 月场次在
  CSV 层不可见（NEEDS_CHECK 非 recommendable），但在 rebuild 层均已被 source_url 观察覆盖（§4）。
- **推荐状态变化全部可解释**：INCLUDED 61→62（=新增 12-10 在 2026-11-27..+30 窗内）、OUTSIDE_WINDOW 38→39（=新增 01-08 在窗外）；
  cross_source_fid_groups 稳定 7。**无无法解释的变化。**
- **异常（如实记录，非缺陷）**：11-22 / 11-28 两条过去场次 source_url 恒空且无法重采集（前序场次已过、实时源无）。

---

## 6. 测试结果

```
test_beijing_music_hall_adapter.py ......... 14 passed
test_phase2_beijing_music_hall_e2e.py ....... 10 passed
test_dedup.py .................................... 2 passed
test_dedup_boundary.py .......................... 10 passed
test_m4_s3_recommendation_filter.py ............ 19 passed
test_m4_s2_read_path.py .........................  3 passed
                                           合计 58 passed, 0 failed
```
（另含上一任务的 55 项相关覆盖）无回归。

---

## 7. 正式发布是否具备条件

**具备（隔离层面）**：
- 重采集批次由**当前正确 Adapter + 真实 Runtime** 产出，source_url 真实且实时 HTTP 200；
- 合并重投影无 run_id 冲突、无丢失、无身份/推荐/价格/票态回归；三指定 event_id 按既往诚实处理；
- 测试全绿；正式指针仍未动（仍为 `20261201-201121-900717`）。

**发布前置（须总控授权后执行，非本任务范围）**：
- 正式 re-delivery 应使用 **live today（2026-12-04 系）** 重跑 M4 投影（窗口前移），并把新 `current_run.json` /
  交付目录指针切到新 delivery_id——本任务**不**执行此类发布动作。

---

## 8. 未解决风险和建议的下一步

1. **两条过去场次（11-22 / 11-28）source_url 恒空**：实时源已不可再采集，任何重采集都无法为其生成逐场 URL；
   其在正式重发布中为 OUTSIDE_WINDOW/历史，不影响窗内推荐质量。建议在正式交付文档标注「历史场次无源页链接」。
2. **正式重发布窗口前移**：若用 2026-12-04 作为 today，则 11-28 等临近场次将转 OUTSIDE_WINDOW，与本次隔离对比
   （今天=2026-11-27）的 INCLUDED 计数不同——属正常时间推移，非异常。
3. **美泉宫 01-01/01-02（scope=None）不入推荐**：正确（分类器标题级判非 CLASSICAL），非缺陷。
4. **下一步**：总控授权后执行正式 re-delivery（live today 重投影 → 新 delivery_id → 切指针 → publish），
   并在交付文档中如实呈现上述 1/2。

---

## 9. 执行者独立自审结论

- 复现/验证均基于真实数据链路与**真实 Runtime 实时重采集**（非 fixture 替代），并逐一比对正式交付与隔离投影。
- 三指定 event_id 逐条核验诚实：1 条成功获得真实 URL，2 条如实记录为过去不可采集、未用其他场次代替。
- 合并采用「新批 + 旧批」双 run、latest-wins，符合既有 M7 增量交付先例；无 run_id 冲突、无重复投影、无遗漏。
- 前后 diff 全量核对：0 丢失、0 非 source_url 字段变化、推荐状态变化 100% 可解释、cross_source_fid_groups 稳定。
- 隔离全流程通过（rebuild PASS + M4 投影 + 58 回归测试全绿），且严格未触碰 Frozen / 其他来源 / 正式交付 / current_run。
- 最终判定 **READY_FOR_FORMAL_DELIVERY**（隔离验收通过）；正式发布须总控另行授权，本任务不发布。

---

## 附：隔离产物清单
```
._m7_bmh_recapture_prep/
├── recapture_audit/_____-c165c5a8fee54bd994b124ecbfc04d65.ndjson   # 实时重采集批次（9 事件，source_url 全真实）
├── recapture.sqlite                                                 # 重采集单源 rebuild
├── isolated_inputs/                                                 # 12 条合并输入（11 正式 + 1 重采集）
├── isolated_proj/m4_s3_manifest.json + m4_s3_recommendations.csv   # 隔离完整增量投影（101 行）
├── merged.sqlite                                                    # 合并 rebuild（供观测级核验）
└── isolated_proj_driver.py                                          # 隔离投影驱动（只读）
```
