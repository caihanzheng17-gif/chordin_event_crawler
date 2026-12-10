# M6 — NCPA 来源元数据最小修复与受控重新发布报告

- 日期：2026-11-23
- 性质：**来源元数据最小修复 + 一次受控重新发布**。仅修正一次性驱动脚本的来源映射，复用冻结 `publish_m4_s3_current.publish()`，仅执行一次正式发布；未重新采集、未调 wticket、未改 NDJSON、未改 Frozen Core / Event Schema / 推荐逻辑 / Renderer / 发布核心。
- **新 delivery_id：`20261123-225315-700822`**（`today=2026-11-23`，window 30 天）。
- 原（有缺陷）交付 `20261123-222705-125912` 与更早归档全部保留。

---

## 1. 修改文件及范围

**仅修改一个非业务一次性驱动脚本：`m6_ncpa_publish_driver.py`**

- **修复方式**：将原先「按文件名前缀 `startswith` 猜来源」改为「从每条 NDJSON 的 `run_header`/`run_meta.source` 直接派生来源」（与推荐链自身信任的 `observations.source` 同一权威值），从根本上消除文件名映射脆弱性。
- 附带：驱动内新增发布前自检（文件存在、source 与 header 一致、期望来源集合完整、szyyt×2、共 8 输入），任一不符即 `SystemExit` 不发布。
- **根因（已实证诊断）**：原驱动 `startswith("_____-ca042fbe")` 对上海音乐厅真实文件名返回 **False**（字面量转录不一致），落回 `split("-")[0]` = `_____` → 4 行 `evidence_level=UNKNOWN` + manifest 标签错标；`meet-in-shanghai` 被截成 `meet`。

## 2. 新 delivery_id
`20261123-225315-700822`

## 3. 8 条输入来源与证据等级（source 均经 NDJSON header 校准，evidence_level 均 REAL_RUNTIME）

| # | source | evidence_level | NDJSON |
|---|---|---|---|
| 1 | 上海音乐厅 | REAL_RUNTIME | `_____-ca042fbe…` |
| 2 | 北京音乐厅 | REAL_RUNTIME | `_____-f8893688…` |
| 3 | meet-in-shanghai | REAL_RUNTIME | `meet-in-shanghai-89e0a5d9…` |
| 4 | szbo | REAL_RUNTIME | `szbo-6a33e1cb…` |
| 5 | szso | REAL_RUNTIME | `szso-d8e546d8…` |
| 6 | szyyt | REAL_RUNTIME | `szyyt-e52edf8d…` |
| 7 | szyyt | REAL_RUNTIME | `szyyt-fee84db6…` |
| 8 | NCPA | REAL_RUNTIME | `NCPA-4825e694….ndjson` |

## 4. 修复前后元数据对比

- **manifest.inputs[].source**：
  - 修复前：`{'_____'(上海音乐厅错), '北京音乐厅', 'meet'(乐游错), 'szbo', 'szso', 'szyyt', 'NCPA'}`
  - 修复后：`{'上海音乐厅', '北京音乐厅', 'meet-in-shanghai', 'szbo', 'szso', 'szyyt'(×2), 'NCPA'}` —— 8 个来源标签全部正确。
- **上海音乐厅 CSV evidence_level（4 行）**：
  - 修复前：`330658f9d9…/9cf7a9b528…/1d6b5e57af…/ea20296ecd…` 全为 `UNKNOWN`
  - 修复后：同上 4 个 event_id 全为 `REAL_RUNTIME`

## 5. 发布后验收

| 项 | 结果 |
|---|---|
| 上海音乐厅 4 条 evidence_level 全部 REAL_RUNTIME | ✅ |
| manifest.inputs[].source 8 个来源标签全部正确 | ✅ |
| 不再出现错误 UNKNOWN 来源证据等级（CSV 中 `evidence_level != REAL_RUNTIME` 行数=0） | ✅ |
| rebuild PASS、run_id_conflicts={} | ✅（cross_source_fid_groups=0） |
| NCPA 29 条仍正常进入推荐（全 INCLUDED） | ✅ |
| 最终 CSV 无重复 event_id | ✅（0） |
| 城市推荐数量与预期一致 | ✅ 北京 32/31/1、上海 4/2/2、深圳 32/9/23 |
| 窗口仍为 [2026-11-23, 2026-12-23] | ✅ NCPA 29/29 在窗内 |
| current_run.json 指向本次新交付 | ✅ `20261123-225315-700822` |
| 原交付 20261123-222705-125912 与更早归档全部保留 | ✅ 5 个归档均在 |

**总体统计（新交付）**：8 runs / 499 观测 / 469 事件 / **68 recommendable**；`INCLUDED 42 / OUTSIDE_WINDOW 26`；`on_sale_subset_count 5`；ON_SALE 9 / UNKNOWN 59；分来源 szyyt 24 / szso 6 / szbo 2 / 北京音乐厅 3 / 上海音乐厅 4 / **NCPA 29**。NCPA source_url 29/29 非空、0 malformed、票务全 UNKNOWN（未调 wticket，已知源限制）。

## 6. 是否存在其他异常

- **无新的功能性异常**。修复后与修复前在「推荐内容/数量/城市/窗口/票务」上完全一致（evidence_level 与 manifest 标签为仅有的修复点，均已纠正）。
- 既有且在边界内的已知限制（非本次引入、未在授权内处理）：NCPA 全 ticket UNKNOWN（未调 wticket）；today 由 11-22→11-23 引起的旧来源窗口位下移（深圳 INCLUDED 11→9）为基线变化，非缺陷；跨源去重未做（授权内明确不顺带处理）。

## 7. 结论

- 来源元数据错误已最小修复（驱动脚本来源映射），并经一次受控重新发布产出 `20261123-225315-700822`。
- 修复前后推荐数据一致，仅元数据（evidence_level / manifest source 标签）得到纠正；全部验收项通过；历史归档与旧交付完整保留。
- 已停止，不继续修改或发布，等待独立审查。

**输出**：`m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261123-225315-700822/`（manifest + CSV + inputs）；`current_run.json` → `20261123-225315-700822`。
