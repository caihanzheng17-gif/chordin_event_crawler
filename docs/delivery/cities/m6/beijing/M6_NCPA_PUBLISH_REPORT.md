# M6 — NCPA 正式接入与单次发布报告

- 日期：2026-11-23
- 性质：**一次正式接入发布**。复用冻结 `publish_m4_s3_current.publish()`，NCPA 隔离 NDJSON 与当前正式交付 7 输入合并（共 8 条输入），`today=2026-11-23`。
- **新 delivery_id：`20261123-222705-125912`**（`local_today=2026-11-23`，window 30 天）。
- 未重新采集 NCPA、未调 wticket、未改任何代码/配置/测试/fixtures/Frozen Core/Event Schema/推荐逻辑/Renderer；未做跨源去重扩展；仅调用一次正式 publish()（单发布者，无并发）。

---

## 1. 发布前核对（通过）

- 8 条输入全部存在；`run_id` 全部互异（无冲突）。
- 当前指针 `20261122-200653-154955`；`M4_S3_CURRENT/current_run.json.tmp` 不存在 → 无进行中发布。
- 既有归档 `20261117-203108-778093 / 20261122-174659-609617 / 20261122-200653-154955` 均保留（发布后复核仍存在）。

## 2. 输入来源与数量（8 条，均 REAL_RUNTIME）

szyyt×2、szso、szbo、meet-in-shanghai(乐游)、北京音乐厅、上海音乐厅、**NCPA**（`NCPA-4825e694….ndjson`）。

## 3. 新交付总体与城市统计

- manifest：`rebuild=PASS`、`run_id_conflicts={}`、`cross_source_fid_groups=0`、`runs_rebuilt=8`、`observations=499`、`events_projected=469`、`recommendable_rows=68`、`status_counts={OUTSIDE_WINDOW:26, INCLUDED:42}`、`on_sale_subset_count=5`。
- CSV 68 行，**无重复 event_id**。
- 分城市（recommendable / INCLUDED / OUTSIDE_WINDOW）：

| 城市 | recommendable | VERIFIED | INCLUDED | OUTSIDE_WINDOW |
|---|---|---|---|---|
| 北京 | 32 | 32 | **31** | 1 |
| 上海 | 4 | 4 | 2 | 2 |
| 深圳 | 32 | 32 | 9 | 23 |

- 票务分布：ON_SALE 9 / UNKNOWN 59；INCLUDED 中 ON_SALE 5 / UNKNOWN 37。

## 4. NCPA 实际贡献

- **29 条** recommendable，全部 **INCLUDED**（0 OUTSIDE），全部位于窗口 `[2026-11-23, 2026-12-23]`。
- `source_url`：29/29 存在，0 malformed（均 `https://www.chncpa.org/ycxm/…`）。
- 票务：29/29 **UNKNOWN**（M6 授权未调 wticket，属已知源限制），`ticket_saleable=False`。
- 北京 INCLUDED 由接入前 3 → 31（NCPA 主导）。

## 5. 发布后验收

| 项 | 结果 |
|---|---|
| `manifest.rebuild == PASS` | ✅ |
| `run_id_conflicts == {}` | ✅ |
| `cross_source_fid_groups == 0` | ✅ |
| CSV 无重复 event_id | ✅（0） |
| NCPA INCLUDED 数量 | ✅ 29 |
| NCPA source_url 有效性 | ✅ 29/29、0 malformed |
| NCPA INCLUDED 在 [11-23..12-23] | ✅ 29/29 |
| 分城市 recommendable/INCLUDED/OUTSIDE | ✅ 见上表 |
| ON_SALE / UNKNOWN 分布 | ✅ 见 §3 |
| `current_run.json` 指向新 delivery_id | ✅ `20261123-222705-125912` |
| 旧交付归档仍存在 | ✅ 3 个历史归档 + 旧指针 CSV 均保留 |

## 6. 异常（如实报告）

**一处元数据缺陷发生（非冻结链缺陷，系一次性驱动脚本的输入来源标注错误）：**

- **现象**：新交付 CSV 中 **4 条上海音乐厅行 `evidence_level=UNKNOWN`**（应为 `REAL_RUNTIME`）；受影响的 4 行全部其它字段（source/event_id/日期/城市/venue/recommendation_status 等）**均正确**。
- **根因**：本次一次性驱动 `m6_ncpa_publish_driver.py` 的 `src_of()` 文件名→来源映射对上海音乐厅输入返回了字面文件名前缀 `_____` 而非 `上海音乐厅`（文件名匹配未命中）。`read_recommendable_rows` 以传入的 source 为 key 取 `evidence_level`，导致 `levels.get("上海音乐厅")` 落回 `"UNKNOWN"`。这是**驱动脚本的映射 bug**，非 `publish()`/`run()`/冻结逻辑缺陷——冻结层按所给 input 标签正确工作。
- **影响面**：仅限 CSV 的 `evidence_level` 列这 4 行；推荐内容（事件、城市、INCLUDED/OUTSIDE、日期、source_url、票务）完全正确；manifest `inputs[].source` 对上海音乐厅/北京音乐厅/乐游的标签亦有文字错标（meet→`meet` 等），属记录性瑕疵，不影响数据。
- **处置**：按任务「不重试、不手工修复、不绕过冻结逻辑」，**未重新发布、未手工改 CSV**。本异常如实上报，待独立审查评估是否需后续受控修复（需另行授权）。

**today 基线说明**：`today` 由交付的 11-22 变更到本次 11-23，旧来源窗口状态随之下移（深圳 INCLUDED 11→9、OUTSIDE 21→23；北京音乐厅 2026-11-22 场次转 OUTSIDE）。INCLUDED 总体 16→42 的增长**主要来自 NCPA +29**，但不能将全部变化归因于 NCPA（today 位移亦改变旧来源 IN/OUT 分布）——已按 §3 分城市如实呈现。

## 7. 结论

- **正式接入成功**：NCPA 已并入正式 Runtime，新交付 `20261123-222705-125912` 产出 68 条可推荐（北京 INCLUDED 3→31），8 源 8 runs，`rebuild PASS`、无 run_id 冲突、无重复 event_id。
- **存在 1 处元数据缺陷**（上海音乐厅 4 行 `evidence_level=UNKNOWN`，源自一次性驱动脚本标注 bug），推荐数据本身正确；按约束未重试/未手工修复，如实上报待审。
- 已停止，不继续修改或发布，等待独立审查。

**输出**：`m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261123-222705-125912/`（manifest + CSV + inputs）；`current_run.json` → `20261123-222705-125912`。
