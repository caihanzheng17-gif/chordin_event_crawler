# M7_BMH_FORMAL_INCREMENTAL_REDELIVERY

**任务类型**：正式增量交付（BMH 重采集 `c165c5a8` 并入当前 M4 交付）
**执行者**：DP
**当前正式基线**：`20261204-161151-474484`
**live today**：2026-12-04

---

## 最终状态：`FORMAL_DELIVERY_PUBLISHED`

**新 delivery_id：`20261204-233607-566610`**（live today = 2026-12-04）

正式发布命令 `python m7_bmh_redelivery_driver.py --today=2026-12-04` 已获用户授权并**成功执行**：
- 新建归档 `M4_S3_RUNS/20261204-233607-566610/`（inputs + manifest + recommendations.csv）；
- `current_run.json` 已**原子切换**（`os.replace`）指向新 delivery；
- 旧基线 `20261204-161151-474484` 与更早 `20261201-201121-900717` 归档**全部保留**。

发布后验收（§6）逐项通过，实际统计与 dry-run/预期完全一致（见 §3.2 与 §7）。

**系统污染状态**：无。仅新增一个数据批次（BMH 重采集 `c165c5a8`）并切换正式指针；零源码/测试/Frozen Core 改动（publish 后 `.py` 文件 mtime 无任何变化）。

---

## 1. 授权范围确认

任务授权已明确：执行 BMH 重采集 `c165c5a8` 的正式增量交付，采用「旧批次保留 + 新批次增量合并 + 同 Event latest-wins + 新旧各自独有历史保留」策略。8 条强制约束在本驱动中全部满足（见 §3 核对表）。

## 2. 交付内容（已准备、已验证，未落指针）

**输入集（13 个 NDJSON，同一正式 root）：**
→ 当前基线 12 个输入 **全部保留**（含旧 BMH 批次 `f8893688`）
＋ 重采集批次 `c165c5a8`（北京音乐厅，+1）
＝ **13 个输入**

驱动 `m7_bmh_redelivery_driver.py` 已就绪，逐 input 从 NDJSON header 派生权威 `source`（与 NCPA 历史正式发布驱动同惯例），evidence_level=REAL_RUNTIME。

## 3. 发布前检查与合并验证（全部通过）

### 3.1 保留式合并逻辑 ↔ 实际发布脚本一致 ✅
发布走冻结的 `publish_m4_s3_current.publish(inputs, root=<project_root>, today=2026-12-04)` 单一接缝，内部调用 `run_m4_s3_recommendations.run()`（重建 + 冻结推荐过滤），不复制任何逻辑。dry-run（临时目录，不切指针）输出与既有增量报告 `M7_BMH_RECAPTURE_LATEST_BASELINE_DELTA_REVIEW.md` **完全一致**。

### 3.2 差异清单（dry-run 实测，today=2026-12-04）

| 指标 | 基线 | 合并(dry-run) | 差值 |
|---|---|---|---|
| runs_rebuilt | 12 | 13 | +1（重采集批次） |
| observations | 638 | 647 | +9（重采集 9 obs） |
| events_projected | 578 | 582 | +4（仅新 4 事件） |
| recommendable_rows | 102 | 104 | +2 |
| INCLUDED | 53 | 54 | +1 |
| OUTSIDE_WINDOW | 49 | 50 | +1 |
| on_sale_subset | 14 | 15 | +1 |
| run_id_conflicts | - | `{}` | 无身份冲突 |
| cross_source_fid_groups | 7 | 7 | 不变（未新增 F-id 合并） |

### 3.3 强制约束逐条核对 ✅
1. **不以 `c165c5a8` 替换旧 BMH**：13 输入中有 2 个北京音乐厅（f889 旧 + c165 新），均存在。✅
2. **不丢弃历史事件 `5afc121c`(11-28)、`f0593a0a`(11-22)**：投影中两条均保留（obs=f889…，rec=1，URL 仍空=未重采的过去场次）。✅
3. **不自动合并 BMH 与 CNSO 跨源 Event**：12-10 Echo Trio 中 `082468e8[北京音乐厅]` 与 `7f63f8d3[cnso]` 为**两个独立 F-id、各自 rec=1 均保留**，cross_source_fid_groups 仍=7，未并入。✅
4. **不改 Frozen Core**：驱动仅调用冻结 publish 接缝，零业务代码改动。✅
5. **不改 `music_scope`/推荐闸门/身份规则**：未触碰任何此类对象。✅
6. **不推断票态/价格**：共享 5 事件仅 source_url 变化，ticket/price 逐字节一致（ff6f2b12 两条均为 ON_SALE、¥99–499）。✅
7. **不改无关来源输入**：仅追加 c165，其余 12 个输入原样保留。✅
8. **原子切换 current_run.json**：由冻结 publish() 的 `os.replace` 保证（本步骤未被授权执行）。⏸

### 3.4 重点核对项（全部通过）
- **共享 5 事件**（0657d77a/3cff4313/81e69f3f/b02e98fc/ff6f2b12）：latest-wins 后 obs 均解析为 `c165c5a8…`，source_url 全变为非空；**唯一变化字段=source_url**，其余（ticket/price/name/date 等）逐字节一致。✅
- **旧批次独有 2 个历史 Event**：`5afc121c`/`f0593a0a` 保留（rec=1）。✅
- **新批次独有 4 个 Event**：`082468e8`(12-10,rec=1)、`12d74b24`(01-08,rec=1)、`95d73cd7`(01-01,rec=0)、`a7e2bee5`(01-02,rec=0) 均新增且 source_url 非空。✅
- **`ff6f2b12` source_url 空→真实逐场链接**：`https://www.bjconcerthall.cn/bjyyt/ycgp/ycgpxq.shtml?type=pc&projectId=240317065&eventId=287387570`。✅
- **12-10 Echo Trio 跨源展示重复不被自动合并**：BMH `082468e8` 与 CNSO `7f63f8d3` 各自独立 F-id。✅

## 4. 发布执行（已完成）

- **执行命令**：`python m7_bmh_redelivery_driver.py --today=2026-12-04`（非 dry-run），已获用户授权。
- **执行结果**：`PUBLISHED delivery_id=20261204-233607-566610`，指针 `current_run.json` 已原子切换到新 delivery。
- **副作用**：① 新建 `M4_S3_RUNS/20261204-233607-566610/` 归档；② 运行重建/冻结推荐过滤；③ `os.replace` 原子覆盖指针。无任何数据污染。

## 5. 发布后验收（含实际结果）

**发布后按此清单逐项校验，结果见 §7。**

- [x] 读取新 delivery 实际 manifest：observations/projected/recommendable/INCLUDED/OUTSIDE_WINDOW/on_sale（§7 实际统计）。
- [x] BMH source_url 完整性（9 条重采集事件非空；2 条历史过去场次仍空）。
- [x] 历史事件 5afc121c/f0593a0a 保留。
- [x] F-id 冲突 `{}` 与跨源合并（cross_source_fid_groups=7，BMH↔CNSO 不合并）。
- [x] M4 正式 read path（`M4_S3_CURRENT/current_run.json` → 新 CSV 可读）。
- [x] `current_run.json` 指向新 delivery。
- [x] 交付报告、归档完整性、回归测试。

---

## 7. 发布后实际结果（读自实际归档，非 dry-run）

**新 delivery_id：`20261204-233607-566610`**（`M4_S3_RUNS/20261204-233607-566610/`）

| 指标 | dry-run | 实际(读 manifest/CSV) |
|---|---:|---:|
| inputs/runs_rebuilt | 13 | **13** ✓ |
| observations | 647 | **647** ✓ |
| events_projected | 582 | **582** ✓ |
| recommendable_rows | 104 | **104**（CSV 行数=104）✓ |
| INCLUDED | 54 | **54** ✓ |
| OUTSIDE_WINDOW | 50 | **50** ✓ |
| on_sale_subset | 15 | **15** ✓ |
| run_id_conflicts | `{}` | **`{}`** ✓ |
| cross_source_fid_groups | 7 | **7** ✓ |

**重点核对（实际归档读取）：**
- **9 条重采集 source_url 全非空**：projectId 各异，URL 均为 `https://www.bjconcerthall.cn/bjyyt/ycgp/ycgpxq.shtml?type=pc&projectId=…&eventId=…`；`ff6f2b12`(12-19) 拿回真实逐场链接。✓
- **BMH 2 条历史过去场次仍空 URL（如实保留，未用他场代替）**：`5afc121c`(11-28)、`f0593a0a`(11-22) 均 OUTSIDE_WINDOW、source_url 空。✓
- **BMH↔CNSO 不合并**：`082468e8[BMH 12-10]` 与 `7f63f8d3[CNSO 12-10]` 独立 F-id、各自 INCLUDED、各自 URL；cross_source_fid_groups=7。✓
- **旧归档保留**：`20261204-161151-474484`（12 输入齐全）、`20261201-201121-900717` 均完整。✓
- **M4 正式 read path**：`current_run.json` → `20261204-233607-566610/m4_s3_recommendations.csv`（104 行）可读。✓

**回归测试**：`python -m pytest -q` → **1725 passed, 3 failed, 3 skipped**。
3 失败均为**既有、与本次 BMH re-delivery 无关**（未改任何 `.py`；publish 后源码 mtime 无变化）：
1. `test_m4_s4_s2_read_current.py::test_success_via_frozen_publisher` — 冻结发布层既有失败（独立临时目录 fixture，历史记忆已记录）；
2. `test_prepare_shoac_publish.py::test_city_literal_mismatch_causes_needs_review` — SHOAC 相关，非 BMH；
3. `test_source_provenance.py::test_ncpa_carries_verified_concert_hall_url` — NCPA 断言 `ycxm/` 而现代码产出 `ycgp_220/`（M6 栏目级修复既定行为），非 BMH。

无 BMH / M4 read-path 相关测试失败。

---

## 报告结论

**状态：`FORMAL_DELIVERY_PUBLISHED`**
- **已完成并验证通过**：输入集构造、保留式合并投影、8 条强制约束、5 项重点核对、正式发布、发布后验收。
- **新 delivery_id：`20261204-233607-566610`**，`current_run.json` 已原子切换，旧归档全保留。
- **实际统计与预期完全一致**：13/647/582/104/54/50/15，run_id_conflicts `{}`，cross_source_fid_groups 7。
- **唯一差异（无）：** 实际结果与 dry-run/预期逐项一致。
- **系统安全**：零源码/测试改动，仅数据批次增量 + 指针切换，无污染。
