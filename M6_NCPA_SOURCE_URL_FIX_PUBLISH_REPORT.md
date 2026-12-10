# M6 — NCPA 来源链接栏目级降级修复（正式交付报告）

- 日期：2026-11-24
- 基线：`20261123-225315-700822`
- 新交付：**`20261124-113544-948074`**
- 性质：一次性输入处理层降级修复；复用冻结 `publish_m4_s3_current.publish()` 接缝。未改冻结核心、Event Schema、推荐逻辑、Renderer、发布核心；未重新采集、未调用 wticket、未生成/猜测逐场详情 URL；未修改任何历史 NDJSON。

---

## 一、修改文件及最小修改范围

新增一个一次性驱动脚本（未改动任何既有文件）：

- `m6_ncpa_source_url_fix_driver.py`（项目根，与既有 `m6_ncpa_publish_driver.py` 并列）
  - 读取**不可变**原始 NCPA NDJSON（`.m6_ncpa_real_run_20261123_212322/audit/...`）；
  - 派生一份**修正副本**写入持久化工作目录 `.m6_ncpa_urlfix_run_20261124_113544/inputs/`，其中每个 observation 行的 `event_json.source_url` 由死链替换为官方栏目链接 `https://www.chncpa.org/ycgp_220/`；其余字段逐字节不变（json 往返保持字段序，仅改 `source_url`）；
  - 将该修正副本作为第 8 个输入，连同既有 7 条输入（source 由 NDJSON header 派生），调用**冻结** `publish(inputs, root, today=2026-11-23)` 接缝发布。

**零改动**：Frozen Seven（7/7）、`publish_m4_s3_current.py`、`run_m4_s3_recommendations.py`、`recommendation_filter`、`sqlite_store`、Renderer、发布核心、任何历史 NDJSON。

**为什么选栏目级链接**：根因是 product_id 误入 ycxm 详情槽位（29/29 全 404），而正确的 ycxm 详情 id 现无可及（非 wticket）来源可映射（见 `M6_NCPA_SOURCE_URL_REPAIR_PREFLIGHT.md`），故逐场修复不可行。栏目链接 `/ycgp_220/` 为官方演出购票栏目页，实测 HTTP 200、非 wticket、非逐场亦非购票目标页，诚实地标记为来源级入口。

## 二、测试/预检

发布前在临时目录 dry-run 完成端到端预检（调用冻结 `run()`，未触碰正式 root）：
- rebuild PASS；run_id_conflicts = {}
- 修正副本：72 行（70 event 行 + 2 控制行），70 个死链 source_url 全部替换，控制行逐字节不变
- event_id 集合修正前后**完全一致**（`event_json.event_id` 与 is_recommendable 均不受 source_url 影响；F-id 本就不含 source_url）
- 仅 `source_url` 字段变化，其余字段 0 差异

## 三、新 delivery_id

**`20261124-113544-948074`**（`M4_S3_RUNS/20261124-113544-948074/`）

## 四、NCPA 29 条链接修复结果

| 项 | 基线 `20261123-225315-700822` | 新交付 `20261124-113544-948074` |
|---|---|---|
| NCPA 行数 | 29 | 29 |
| event_id 集合 | 29 个 | **相同 29 个** |
| source / evidence_level | NCPA / REAL_RUNTIME | **相同** |
| recommendation_status | 全 INCLUDED | **全 INCLUDED** |
| source_url | 29 个不同死链（`/ycxm/...` 404） | **全部 = `https://www.chncpa.org/ycgp_220/`（1 个）** |
| 链接可用性 | 404 | **HTTP 200（已实测）** |

新交付 `inputs/NCPA-...ndjson`（修正副本，审计依据）：70 行 column-link、0 行死链、2 控制行。

## 五、修复前后推荐数据对比

- 总 recommendable 行数：**68 = 68**
- 状态构成：42 INCLUDED + 26 OUTSIDE_WINDOW（基线一致）
- 非 NCPA 行除 `source_url` 外变化：**0**
- 重复 event_id：**无**
- 推荐内容/字段（event_id、filter 输出、ticket_label/saleable、program、performers 等）除 NCPA `source_url` 外：**0 差异**

## 六、历史归档保留情况

`M4_S3_RUNS/` 现存全部交付（由旧到新），历史均未改写：
```
20261117-203108-778093   （保留）
20261122-174659-609617   （保留）
20261122-200653-154955   （保留）
20261123-222705-125912   （保留，仍含原始 29 条死链——未被追溯修改）
20261123-225315-700822   （基线，保留，仍含原始 29 条死链）
20261124-113544-948074   （新交付，NCPA source_url 已修复）
```
原始 live-run NDJSON（`.m6_ncpa_real_run_20261123_212322/audit/...`）md5 校验不变（未修改）。

## 七、验收结果（对照 §四 逐项）

| # | 判据 | 结果 |
|---|---|---|
| 1 | NCPA 29 source_url 全为指定栏目链接 | ✅ PASS |
| 2 | 链接访问非 404 | ✅ PASS（HTTP 200） |
| 3 | NCPA 29 event_id/source/evidence_level 与基线一致 | ✅ PASS |
| 4 | NCPA 29 全 INCLUDED | ✅ PASS |
| 5 | recommendable 仍 68、推荐内容无意外变化 | ✅ PASS（68=68；非 NCPA 0 差异） |
| 6 | 无重复 event_id | ✅ PASS |
| 7 | rebuild PASS、run_id_conflicts={} | ✅ PASS |
| 8 | current_run.json 指向新交付 | ✅ PASS（`20261124-113544-948074`） |
| 9 | 基线及更早归档全保留 | ✅ PASS |

## 八、遗留问题

- **栏目级降级**：source_url 现为官方栏目入口，非逐场详情/曲目页，`program` 恒为空（源端限制，非伪造）；要恢复逐场节目/曲目能力需新增「product_id → ycxm 详情 id」映射（现无可及来源），属新立项。
- 与 `M6_NCPA_METADATA_FIX` 观点一致：NCPA 推荐数据本身未受本次链接修复影响（仅 source_url 列变化）。

## 九、说明（done）

已完成并停止，等待独立审查。
