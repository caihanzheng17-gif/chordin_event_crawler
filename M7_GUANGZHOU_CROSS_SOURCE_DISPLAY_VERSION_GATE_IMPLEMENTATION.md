# M7_GUANGZHOU_CROSS_SOURCE_DISPLAY_VERSION_GATE_IMPLEMENTATION — 版本门禁修正 + M4 消费端验证

- 日期：2026-12-03
- 前置：M7_GUANGZHOU_M4_CROSS_SOURCE_DISPLAY_DEDUP_POST_IMPLEMENTATION_REVIEW（发现版本门禁只检查非空）
- 范围：实现版本门禁严格化 + 补 M4 消费端验证；**最小改动**
- 边界遵守：未改 Frozen Core（7 文件 mtime 2026-09 未变）；未改 `cross_source_matching.py`（仅只读 import）；未改 `current_run.json`（仍 `20261201-201121-900717`）；未发布；未改匹配规则/自动合并；未扩大到其他城市/未重审广州来源

---

## 0. 结论速览

| 验收项 | 结果 |
|---|---|
| 1. 版本门禁只接受 `MATCHING_RULE_VERSION` | ✅ 精确匹配；缺失/未知/非法一律 passthrough |
| 2. 广州 49 → 35、14 组折叠 | ✅ 真实数据复跑仍 49→35 / 14 groups |
| 3. 深圳 32 条 1:1 不误折叠 | ✅ 32 条全 unmerged；14 组 member_sources 全 = {gso, xinghai} |
| 4. 缺失/非法 sidecar 回退原始 rows | ✅（schema/版本/缺失均 passthrough） |
| 5. 权威 counts/manifest/来源/事件/观察/票务证据正确 | ✅ verbatim 透传 + evidence 逐字段保留 |
| 6. M4 消费端读取正确 delivery_id 的 sidecar | ✅ 路径绑定 + 真实根落空回退不串用 |
| 7. 测试 | ✅ 定向 32 通过；全量 1710 p / 2 既有 / 3 skip，零新增 |
| 8. 无 Frozen/current_run 改动 | ✅ mtime 全核验 |

---

## 1. 修改文件（最小集）

| 文件 | 修改 | 原因 |
|---|---|---|
| `scripts/fold_m4_s3_cross_source_display.py` | ① 顶部将 `chordin_event_crawler` 插入 sys.path 并 `from pipeline.cross_source_matching import MATCHING_RULE_VERSION`；② `read_sidecar` 版本检查由「非空」改为「**精确等于 MATCHING_RULE_VERSION**」，并更新 docstring | 版本门禁严格化；单一事实来源 = matcher 常量 |
| `chordin_event_crawler/tests/test_fold_m4_s3_cross_source_display.py` | 新增 4 个版本门禁用例（认可折叠 / 未知 passthrough / 缺失 passthrough / 非字符串 passthrough） | Task §三 1-4 |
| `chordin_event_crawler/tests/test_m4_s3_cross_source_read_current.py` | `write_delivery` 增 `sidecar_rule_version` 覆写；新增 3 个消费端版本门禁用例（未知回退 / 缺失回退 / 认可仍折叠） | Task §三 5 + 消费端路径 |

**未动**：任何 Frozen Core、`cross_source_matching.py`（只读 import，mtime 12:38 前置未被我改）、其他 adapter、`current_run.json`。

---

## 2. 版本门禁行为（核心改动）

`read_sidecar`（fold_m4_s3_cross_source_display.py）原逻辑：`not _present(rule_version)` → 即**任何非空版本都接受**。
修正后：

```python
if doc.get("rule_version") != MATCHING_RULE_VERSION:
    return None, _error("SIDECAR_INVALID",
        f"sidecar rule_version ... is not the recognised ... (missing/unknown/illegal version -> passthrough, never fold)")
```

- 唯一认可版本 = `MATCHING_RULE_VERSION`（`cross_source_matching.py:62` = `"1.1.0-provisional"`），**单一事实来源**（import 而非复制字面量，避免漂移）。
- **缺失** / **未知**（如 `9.9.9-future`）/ **非法**（非字符串，如 `12345`）→ 一律 `SIDECAR_INVALID`（非致命）→ `fold(rows, None, err)` 走 passthrough → 返回**原始 rows**、`dedup_applied=false`、`rule_version=None`。
- 保留既有 sidecar↔delivery_id 隔离机制（`resolve_sidecar_path` 按 `<root>/M4_S3_RUNS/<delivery_id>/cross_source_matches.json`，域外 sidecar 不读取）。
- 边界的**展示层**（`fold_m4_s3_cross_source_display.py`）与**消费端**（`read_m4_s3_cross_source_current.py` 复用其 `read_sidecar`）同一版本门禁生效，一处修改两处一致的。

---

## 3. Sidecar 隔离验证（消费端）

- **路径绑定**：`read_current_display` → `resolve_sidecar_path(root, delivery_id, explicit)` 只在当前 delivery 的 archive 路径找 sidecar。测试 `test_default_sidecar_path_is_bound_to_current_delivery_id`：d0 有合法 sidecar 而当前 d1 无 → 只读 d1 → 落空回退，不串 d0。
- **显式 --sidecar 域外安全**：`test_explicit_sidecar_wrong_delivery_degrades_safely_not_misfolds`：跨 delivery 显式 sidecar 其成员不在当前 CSV → 折叠自守（`(source, obs_id)` 成员键）→ 全 passthrough，不误折叠。
- **真实根复跑**（read-only）：
```
delivery_id: 20261201-201121-900717
dedup applied: False  rows: 99->99  groups: 0
sidecar_path: M4_S3_RUNS\20261201-201121-900717\cross_source_matches.json
sidecar_detail: sidecar not found (该 delivery 无 sidecar -> 回退原始 rows)
counts.rows: 99 (权威 verbatim)
```
→ 消费端读的是**该 delivery 自己的** sidecar 路径；缺失即回退，**绝不读其他 delivery 的 sidecar**。

---

## 4. 广州 / 深圳对照（真实数据复跑，新代码）

### 4.1 认可版本折叠（广州 49→35）
```
python scripts/fold_m4_s3_cross_source_display.py \
  --csv ._m7_gz_display_baseline/m4_s3_recommendations.csv \
  --sidecar ._m7_gz_display_baseline/cross_source_matches.json --out <iso>
rows_before 49 / rows_after 35 / merge_groups 14 / merged_duplicates 14 / used_matches 14
rule_version 1.1.0-provisional / dedup_applied true
```
- 展示 35 = 21 未折叠 + 14 折叠（各 2 成员 GSO×星海）。
- Evidence 逐字段保留（无跨源污染）：
  - cs-group-0001：rep=xinghai(ON_SALE)，members gso(UNKNOWN)+xinghai(ON_SALE)，prices gso `￥380/280/180/80` / xinghai `¥80–380` 各自 verbatim。
  - cs-group-0002：gso `￥680/480/380/280/180/80` / xinghai `¥80–680`。

### 4.2 未知版本 passthrough（负例，真实数据）
```
把 sidecar rule_version 改为 9.9.9-future 后重跑：
dedup_applied false / rows 49->49 / groups 0 / used_matches 0 / rule_version null
sidecar_detail: "rule_version '9.9.9-future' is not the recognised '1.1.0-provisional' ..."
```

### 4.3 深圳 32 条 1:1（组合展示产物 ._m7_gz_sz_display_folded）
```
manifest rows_before 81 / rows_after 67 / merge_groups 14
total display 67 = 广州(49->35 折叠) + 深圳(32 passthrough)
shenzhen rows: 32 (szyyt 24 / szso 6 / szbo 2)，ALL unmerged（display_merged=False）
每个 merge group member_sources 恰好 = {gso, xinghai}；无任何含深圳来源的组
```
→ 深圳 32 条恒 1:1，不被折叠。

---

## 5. M4 消费端实际读取路径

```
read_current_display(root):
  1. 冻结 read_m4_s3_current.read_current(root)         # 正式读：指针/路径安全/manifest/CSV 校验
  2. status != OK -> 原样传播错误（不折叠）
  3. delivery_id <- current_run.json
     sidecar_path <- resolve_sidecar_path(root, delivery_id, explicit)
                     = <root>/M4_S3_RUNS/<delivery_id>/cross_source_matches.json
  4. read_sidecar(sidecar_path)  [含版本门禁]
  5. fold(rows, doc, err)
     - doc 合法且 version==MATCHING_RULE_VERSION -> 应用折叠（展示视图）
     - 否则 -> 原始 rows（applied=false，绝不猜测关系）
  6. counts/manifest = 正式读 verbatim；rows = 展示视图
```
既有 M4 消费者仍直接用冻结 `read_m4_s3_current`，本 wrapper 为其 opt-in 展示路径，未改冻结读取器。

---

## 6. 测试结果

### 6.1 定向
```
PYTHONUTF8=1 python -m pytest \
  chordin_event_crawler/tests/test_fold_m4_s3_cross_source_display.py \
  chordin_event_crawler/tests/test_m4_s3_cross_source_read_current.py -q
32 passed
```
（原 25 → 32：+4 fold 版本门禁、+3 消费端版本门禁）

### 6.2 全量（实际运行）
```
PYTHONUTF8=1 python -m pytest chordin_event_crawler/tests/ -q
1710 passed / 2 failed / 3 skipped
```
- 2 failed = **既有、无关**基线（`test_success_via_frozen_publisher`、`test_ncpa_carries_verified_concert_hall_url`），不引用本改动。
- **零新增失败。**

### 6.3 覆盖任务 §三 8 项
| # | 要求 | 覆盖 |
|---|---|---|
| 1 | 认可版本正常折叠 | ✅ `test_recognised_version_still_folds`（fold）+ `test_recognised_version_sidecar_still_folds_through_chain`（消费端）+ 真实数据 49→35 |
| 2 | 未知版本 passthrough | ✅ `test_unknown_rule_version_is_passthrough`（fold）+ `test_unknown_rule_version_sidecar_falls_back_when_delivery_bound`（消费端）+ 真实负例 |
| 3 | 缺失版本 passthrough | ✅ `test_missing_rule_version_is_passthrough`（fold）+ `test_missing_rule_version_sidecar_falls_back`（消费端） |
| 4 | 非法 sidecar passthrough | ✅ `test_wrong_schema_sidecar_is_passthrough` + `test_non_string_rule_version_is_passthrough`（fold）+ `test_fallback_when_sidecar_invalid_schema`（消费端） |
| 5 | delivery_id 不匹配不读错误 sidecar | ✅ `test_default_sidecar_path_is_bound_to_current_delivery_id` + `test_explicit_sidecar_wrong_delivery_degrades_safely_not_misfolds` + 真实根复跑落空回退 |
| 6 | 广州 49→35 | ✅ 真实数据 |
| 7 | 深圳 32→32 | ✅ 真实数据（32 全 unmerged） |
| 8 | 原始 rows + 证据字段不丢失 | ✅ `test_display_rows_preserve_all_original_columns` + 真实数据 evidence 逐字段 verbatim |

---

## 7. 工程约束/边界遵守确认

- ✅ 未改 Frozen Core（event/dedup/identity/event_diff/event_lifecycle/quality_flags/validate mtime 全 2026-09）。
- ✅ 未改 `cross_source_matching.py`（mtime 12:38 前置早于我的改动；本次仅只读 import 其常量）。
- ✅ 未改匹配规则/自动合并逻辑；展示去重仍仅通过 sidecar 关系，未放宽匹配阈值。
- ✅ 未改 `current_run.json`（仍 `20261201-201121-900717`）、未正式发布。
- ✅ 未扩大到其他城市 / 未重审广州来源。
- ✅ 最小改动：仅 1 个脚本 + 2 个测试文件。

---

## 8. 未解决问题（非本次范围 / 已知边界）

1. **正式 delivery 归档内无 sidecar**：`read_current_display` 对 `20261201-201121-900717` 只能回退（99→99）。展示去重产物在隔离目录下生成（`._m7_gz_*`），未发布进 M4_S3_RUNS。这是既有「展示层 ≠ 权威层 / 未发布」边界，非缺陷；正式发布时需把匹配 sidecar 落到对应 delivery 归档。
2. 版本常量 `MATCHING_RULE_VERSION` 现由 fold 脚本 import matcher 常量，若未来 matcher 升级版本，需同时交付相符 sidecar（门禁会拒绝旧/新不符版本 → 安全回退，符合预期）。
3. `_present` 仍被 `_rep_priority`/`_DETAIL_FIELDS` 使用，无死代码。

---

**本任务完成即暂停；等待总控验收；未自行发布。**
