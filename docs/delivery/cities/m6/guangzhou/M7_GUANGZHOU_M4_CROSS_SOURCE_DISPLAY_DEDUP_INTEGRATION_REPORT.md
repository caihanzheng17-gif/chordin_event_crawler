# M7_GUANGZHOU_M4_CROSS_SOURCE_DISPLAY_DEDUP_INTEGRATION_REPORT — 展示折叠接入正式 M4 读取链路

- 日期: 2026-12-03（隔离目录端到端验证；`local_today=2026-12-03`，展示去重与窗口无关）
- 类型: 正式读取链路接入（非重新设计/非重开发匹配器）
- 前置: `fold_m4_s3_cross_source_display.py`（展示折叠能力，已隔离验收）+ 匹配器 16/16 召回（已验收）
- 边界遵守: **未改 Frozen Core / Event / Observation / identity / dedup / 推荐资格 / 票务规则 / F-id / P-id / 任何 Adapter**；未自动合并/删除；未改 `current_run.json`、未发布；展示去重仅通过 sidecar 关系，未放宽匹配阈值

---

## 0. 结论速览

| 判定项 | 结果 |
|---|---|
| 正式 M4 读取入口 | `scripts/read_m4_s3_current.read_current()`（冻结只读消费者） |
| 最小调用位置 | **包装（wrap）`read_current`**，不改动冻结消费者；新增 `scripts/read_m4_s3_cross_source_current.py` |
| sidecar 缺失/无效 | ✅ 回退原始结果（`applied=false`，rows=原样），0 猜测 |
| 形式读取出错 | ✅ 原样传播（不折叠、不掩盖错误） |
| 证据保留 / 字段不传播 | ✅ 每源保留 source/event_id/obs_id/source_url/票态/票价；代表行只带自身值，**票价/票态/节目不跨源传播** |
| 真实 GSO+星海 全链 | ✅ 49 → **35** 展示（14 组重复折叠，官方 counts 保持 49） |
| 深圳 / MIXED / 既有消费者 | ✅ 深圳 32 行 passthrough、MIXED 不进推荐、`read_current` 兼容不改 |
| 定向/全量测试 | ✅ 新增 11 定向 passed；全量 **1638 passed / 5 既有失败 / 3 skip**，零新增 |

---

## 1. 正式 M4 读取入口 & 最小调用位置

- **正式入口** = `scripts/read_m4_s3_current.read_current(root)`：冻结只读消费者，负责指针/路径安全/manifest/CSV 校验并返回权威 `rows`（`status=="OK"`）。
- **最小 hook** = **不改冻结消费者**，新增包装入口 `scripts/read_m4_s3_cross_source_current.read_current_display(root, sidecar=None)`：
  1. 调用正式 `read_current(root)`；
  2. 出错 → 原样传播该错误（`ERROR_*` + 说明，不回退成 OK、不折叠）；
  3. 成功 → 定位 sidecar（显式 `--sidecar`，否则约定路径 `<root>/M4_S3_RUNS/<delivery_id>/cross_source_matches.json`）；
  4. sidecar 存在且校验通过（`schema==cross_source_matches` + `rule_version` + `matches`）→ 应用 `fold_m4_s3_cross_source_display.fold`；
  5. sidecar 缺失/不可读/非法 schema → **回退**：`rows` = 权威原样，`cross_source_dedup.applied=false`。

**返回契约（成功时）**：
- `rows` = **展示视图**（去重后；回退时=原始行）；
- `counts`/`manifest` = 正式读取的**权威**计数，逐字节原样透传（`counts.rows` 可能 > `len(rows)`，仅在折叠重复时，即为展示去重的目的）；
- `cross_source_dedup` = 审计块（applied/rows_before/rows_after/merge_groups/merged_duplicates/used_matches/rule_version/sidecar_detail/sidecar_path）。

---

## 2. 修改 / 新增文件

| 文件 | 类型 | 说明 |
|---|---|---|
| `scripts/read_m4_s3_cross_source_current.py` | **新增** | 正式读取包装层：`read_current_display(root, sidecar=None)` + CLI |
| `chordin_event_crawler/tests/test_m4_s3_cross_source_read_current.py` | **新增** | 11 个定向测试 |
| `scripts/fold_m4_s3_cross_source_display.py` | 1 行字段 | `_EVIDENCE_FIELDS` 追加 `ticket_price`（每成员**自身**票价入证据，可审计"不传播票价"） |
| 未改任何既有生产文件 | — | 未动 `read_m4_s3_current.py`、monitário、Frozen、adapter、`current_run.json` |

---

## 3. 全链端到端验证（真实 GSO+星海）

隔离 delivery 根（含 `current_run.json` 指针 + 归档 + 约定路径 sidecar），调用 `read_current_display`：

- **status OK**；权威 `counts` 保持 `{rows:49, recommendable_rows:49, on_sale_observed:11}`；
- **`cross_source_dedup`**：`applied=true`，`rows_before=49 → rows_after=35`，`merge_groups=14`，`merged_duplicates=14`，`used_matches=14`，`rule_version=1.1.0-provisional`；
- **展示 `rows` = 35**（14 组重复各成一条，代表=星海 ON_SALE；其余 21 条单源/特例原样）；
- 01-01（已 F-id 折叠单行，`display_merged=False`，不重复计数）；03-14（MIXED 所记伙伴不在 CSV，GSO 单行保留，`music_scope=CLASSICAL` 不变）。

---

## 4. 回退行为（sidecar 缺失 / 无效 / 读错）

| 情形 | 结果 |
|---|---|
| 无副作用 sidecar 文件 | `applied=false`，`rows=49`（原样），`sidecar_detail=sidecar not found` |
| sidecar 非法 schema | `applied=false`，`rows=49`，`sidecar_detail=sidecar schema != 'cross_source_matches'` |
| 正式读取错（指针缺失） | 传播 `ERROR_POINTER_MISSING`，`rows` 不存在，绝不折叠、绝不掩盖 |

→ 满足"sidecar 缺失、无效时回退原始结果"，且**绝不猜测匹配关系**。

---

## 5. 不传播票价 / 票态 / 节目 字段（任务 §二-4）

- 每组代表行 = 单一来源（星海）整行：`ticket_status=ON_SALE`、`ticket_price=¥80–380`、`program`=星海原节目；
- `cross_source_evidence` 逐成员保留**各自** source/event_id/latest_obs_id/source_url/ticket_status/ticket_label/ticket_price/recommendation_status；
- 验证（12-18 组）：代表行 `ticket_price==xinghai.ticket_price`；gso 成员证据 `ticket_status=UNKNOWN`、`ticket_price=￥380/280/180/80` 原样。**无跨源覆盖/无合价/无节目混抄**。

---

## 6. 深圳 / MIXED / 既有消费者兼容（任务 §二-6）

- **深圳**（合并 6-run：146 观测 / 117 投影 / 81 推荐）：`read_current_display` → `applied=true`，`rows_before=81 → rows_after=67`（仅 14 组 GSO×星海）；深圳 32 行全 `display_merged=False`，0 误合并、0 数量异常；sidecar 0 条触及深圳。
- **MIXED**：星海 03-14 MIXED 不在推荐 CSV → 不折叠；GSO 03-14 单行，资格不变。
- **既有消费者**：`read_m4_s3_current.read_current` **未被修改**，返回权威 2 行、原 22 列（无新列）；包装层在其上叠加展示视图。既有消费者继续使用原函数不受影响（专项测试）。

---

## 7. 测试结果

- 新增定向 `tests/test_m4_s3_cross_source_read_current.py`：**11 passed**。
- 既有相关：`test_fold_m4_s3_cross_source_display.py`（11）、`test_cross_source_matching.py`（42）均通过。
- 全量（repo 根）：**1638 passed / 5 failed / 3 skipped**。
- 5 failed 全为**既有、与本改动无关**（这些测试不 import 新脚本/新字段）：
  - `test_success_via_frozen_publisher`（既有 frozen_publisher）；
  - `test_ncpa_carries_verified_concert_hall_url`（NCPA source_url M6 修正后的既有失配）；
  - `test_v18_*` / `test_cli_subprocess_is_read_only`（GBK 子进程 stdout，Windows 既有限制）。
- **零新增失败**（1627 → 1638 全为新增本层测试）。

---

## 8. 边界遵守确认（任务 §五 与集成约束）

- ✅ 未改 Frozen Core / Event / Observation / identity / dedup / 推荐资格 / 票务规则 / F-id / P-id / 任何 Adapter。
- ✅ 未自动合并或删除 Event / Observation。
- ✅ 未改 `current_run.json`、未正式发布。
- ✅ 展示去重仅通过 sidecar 关系，未放宽匹配阈值、未改匹配器规则。
- ✅ 未重新设计/重开发跨源匹配器与展示折叠（仅接入正式读取链路）。

---

## 9. 交付物

- 新增脚本 `scripts/read_m4_s3_cross_source_current.py`、`scripts/fold_m4_s3_cross_source_display.py`（1 行证据字段）+ 新增测试 `tests/test_m4_s3_cross_source_read_current.py`。
- 隔离验证：GSO+星海 49→35 展示（14 组）；合并深圳 81→67；深圳/MIXED/01-01/单源/回退全验证。
- **未自行发布正式交付**；等待总控验收。
