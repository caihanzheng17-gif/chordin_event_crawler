# R1-T1 天津正式交付发布记录

Date: 2026-12-10（北京时间）
执行：DP（Task 1）。用户已明确授权：将候选交付 `20261209-225954-000948` 切换为正式 `current_run` 并完成正式交付发布。本任务**仅**授权正式交付切换与发布；未授权 Git commit/push，不更新 Notion。

边界遵守：未新建/重建 M4 存档（候选已存在且 rebuild PASS，直接原子切换指针）；未删除任何历史证据；未改 Frozen Core / 推荐逻辑 / schema；未改代码。

---

## 1. 发布前核对（全部通过）

| 核对项 | 结果 |
|---|---|
| 候选目录 `M4_S3_RUNS/20261209-225954-000948/` | 存在：`inputs/` + `m4_s3_manifest.json` + `m4_s3_recommendations.csv` |
| manifest `rebuild` | **PASS** |
| 16 路 inputs | 全部存在、非空、全部 `REAL_RUNTIME`（15 全局 + 1 tjyy8） |
| manifest counts | observations=753 / events_projected=687 / recommendable_rows=162 |
| status_counts | INCLUDED=62 / OUTSIDE_WINDOW=100 |
| on_sale_subset_count | 30 |
| run_id_conflicts / warnings | `{}` / `[]`（0 冲突、0 告警） |
| cross_source_fid_groups | 8 |
| render 只读校验 | `render_m4_s3_current --archive …` → **OK: rendered 162 recommendations** |
| R1-F-A 最终场次核对结论 | 候选正确、内部一致；7 行 tjyy8 全部可回溯 observation，与官网排期吻合（见 `R1_F_A_TJYY8_SESSION_RECONCILIATION.md`） |

## 2. 发布动作

按既有项目的原子指针切换方式（写 `current_run.json.tmp` → `os.replace` 到 `M4_S3_CURRENT/current_run.json`），将 `current_run` 指向候选 `20261209-225954-000948`。未重新运行 `publish_m4_s3_current.publish()`（其不可变归档守卫会拒绝已存在的 delivery_id，且任务要求切换既有候选、不新建存档）。

- **新 current_run 指针**：`delivery_id = 20261209-225954-000948`
- **旧 current_run 指针**（更替前）：`20261209-024558-808520`（广州正式交付）——**保留为历史基线，未删除**

## 3. 发布后核对（全部通过）

`read_m4_s3_current.read_current()` 直读新指针结果：

| 核对项 | 值 |
|---|---|
| STATUS | **OK** |
| delivery_id | 20261209-225954-000948 |
| pointer.csv_path | M4_S3_RUNS/20261209-225954-000948/m4_s3_recommendations.csv |
| recommendable_rows | 162 |
| manifest_status_sum（CSV↔manifest 一致） | 162 |
| on_sale_observed（CSV 实测） | 30 |
| pipeline_on_sale（manifest） | 30 |
| issues | **[]（无）** |

（注：`read_m4_s3_current.py` 在 Windows GBK 控制台的 `print` 有 stdout 编码告警，属该脚本既有环境怪癖，`read_current()` 本身返回 OK，与指针/数据无关。）

## 4. 核心统计（正式交付 `20261209-225954-000948`）

| 指标 | 正式基线（旧 024558-808520） | 正式交付（新 225954-000948） | 天津增量 |
|---|---|---|---|
| observations | 710 | **753** | +43 |
| events_projected | 644 | **687** | +43 |
| recommendable_rows | 155 | **162** | +7 |
| INCLUDED | 57 | **62** | +5 |
| ON_SALE 子集 | 25 | **30** | +5 |
| runs_rebuilt | 15 | **16** | +1 (tjyy8) |

## 5. 天津来源（tjyy8）贡献

- recommendable 行：**7**（5 INCLUDED + 2 OUTSIDE_WINDOW，全部 ON_SALE）
- 5 INCLUDED：全套勃拉姆斯交响曲 一(12-11)、缘缘知音·吉他与大提琴(12-12)、经典歌剧《茶花女》(12-24)、弦乐四重奏烛光音乐会(12-26)、喜洋洋国风跨年(12-31 20:00)
- 2 OUTSIDE_WINDOW：“荷花奖”获奖舞剧《破冰》(01-23 / 01-24)，超出 +30 天窗，正确不 included
- 全部增量与 R1-F-A 结论一致，无跨源冲突（run_id_conflicts={}）、无重复、场馆/日期/票态核对通过

## 6. 发布结果与异常

- **结果**：发布成功。`current_run` 已原子切换到 `20261209-225954-000948`；`read_current` → STATUS OK、issues=[]。
- **异常**：
  1. `read_m4_s3_current.py` 在 GBK 控制台 print 时报 `UnicodeEncodeError` —— 既有 stdout 编码怪癖，非本发布引入，`read_current()` 逻辑 OK（已用 UTF-8 IO 转储验证）。
  2. 无其他异常。

## 7. 交付物清单
1. `M4_S3_CURRENT/current_run.json` → 已指向 `20261209-225954-000948`（本轮唯一状态变更）。
2. 本发布记录：`R1_T1_TJYY8_FORMAL_PUBLISH_RECORD.md`。

## 8. 边界确认
- [x] 未 Git / push；未 Notion。
- [x] 旧正式交付 `20261209-024558-808520` 作为历史基线完整保留（未删除/覆盖）。
- [x] 全部历史运行目录（6 个）原样保留。
- [x] 未改 Frozen Core / M4 推荐逻辑 / schema / 任何代码。
