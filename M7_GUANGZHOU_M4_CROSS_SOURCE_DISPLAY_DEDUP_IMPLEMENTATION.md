# M7_GUANGZHOU_M4_CROSS_SOURCE_DISPLAY_DEDUP_IMPLEMENTATION — GSO × 星海 跨来源候选关系接入 M4 展示层

- 日期: 2026-12-03（各 run 用显式输入 + 隔离目录；`local_today=2026-12-03`，展示去重逻辑与窗口无关）
- 类型: 展示层只读去重实施（隔离验证，不发布）
- 前置: `M7_CROSS_SOURCE_MATCHING_GZ_MINIMAL_EXTENSION`（匹配器 16/16 召回已验收）→ 本任务让 **M4 展示层安全消费**这些候选关系，解决广州双源重复推荐
- 边界遵守: **未改 Frozen Core / Event / identity / dedup / 分类器 / 推荐资格 / 票态 / F-id / P-id / 任何 Adapter**；未自动合并/删除 Event/Observation；未改 `current_run.json`、未发布正式交付；展示去重仅通过 sidecar 关系，未放宽匹配阈值

---

## 0. 结论速览

| 判定项 | 结果 |
|---|---|
| 14 场可推荐重复项 → 展示 | ✅ **35 条（15→合并为 14，显示 28→14）** |
| 01-01 精确 F-id 已折叠 | ✅ 单行保留，**不重复计数** |
| 03-14 MIXED | ✅ 不进入/不变更推荐资格（单 GSO 行原样） |
| 星海 ON_SALE + GSO UNKNOWN | ✅ 只展示一条（代表=星海 ON_SALE），双方证据保留，票态**互不覆盖** |
| 仅单来源事件 | ✅ 与改动前一致（passthrough） |
| 无/invalid sidecar | ✅ 回退 passthrough，原 M4 行为不变，0 猜测 |
| 深圳现有来源 | ✅ 32 行 1:1 passthrough，**0 误合并、数量无异常** |
| 同日同馆不同场次负例 | ✅ 不合并 |
| 原始 Event / Observation | ✅ **完全不变**（fold 只读） |
| 全量测试 | ✅ 1627 passed / 5 既有失败 / 3 skip；**零新增** |

---

## 1. 修改文件与新增文件

| 文件 | 类型 | 说明 |
|---|---|---|
| `scripts/fold_m4_s3_cross_source_display.py` | **新增** | 只读展示层去重：读取 M4 推荐 CSV + M7 sidecar，把 POSSIBLE_MATCH/SAME_EVENT 且双端均在推荐 CSV 的同场对折叠为一条展示推荐 |
| `chordin_event_crawler/tests/test_fold_m4_s3_cross_source_display.py` | **新增** | 11 个测试（核心折叠 / 01-01 / 03-14 / 单源 / 负例 / fallback / 传递链 / 列保留 / 资格不变） |
| （未改任何既有生产文件） | — | 不动 Frozen、`models/event.py`、`pipeline/dedup.py`、identity、classify、recommendation_filter、任何 adapter、`run_m4_s3_recommendations.py`、`publish_*`、`current_run.json` |

**展示层同场对组织方式**（`fold()`）：
1. 以 `(source, latest_obs_id)` 键控 M4 推荐 CSV 行；sidecar 端点以 `(source, obs_id)` 键控（同 id 格式）。
2. **仅当** sidecar 匹配的两端点都映射到**不同**的推荐 CSV 行时才建合并边；任一端无 CSV 行（如 MIXED 伙伴未进推荐、或已被精确 F-id 折叠成单行）→ 不建边 → 该可推荐侧保持单条。
3. 并查集（union-find）对边求连通分量，支持传递链 A~B~C → 一条。
4. 每组选**代表副本**（任务 §二-5 优先级）：VERIFIED > NEEDS_CHECK（data_status）→ source-reported ON_SALE > UNKNOWN（ticket_status）→ 信息完整度 → (source, latest_obs_id) 确定性兜底。
5. 输出 = 代表行原文 + `display_group_id` + `display_merged` + `cross_source_evidence`（JSON 数组，逐成员保留 source/event_id/obs_id/event_name/票态/推荐状态/source_url 等原文）。
6. 输出目录由 `--out` 指定，**禁止写入 `M4_S3_RUNS` / `M4_S3_CURRENT`**；绝不动源 M4 产物。

**sidecar 校验（绝不猜测）**：
- 无 `--sidecar` / 文件缺失 / JSON 不可读 / `schema != "cross_source_matches"` / 缺 `rule_version` / 缺 `matches` → **回退 passthrough**（每条 CSV 行即一条展示），在 manifest 记录 `dedup_applied=false` 与原因。

---

## 2. 验证场景（任务 §四）

隔离目录证据：`._m7_gz_display_baseline/`（源 M4 CSV + sidecar）、`._m7_gz_display_folded/`（GSO×星海折叠）、`._m7_gz_sz_display_folded/`（+深圳折叠）。

### 2.1 14 场可推荐重复项 → 14 展示，非 28
`GSO(25)+星海(41)` 真实 run → M4 推荐 49 行（含 14 组 gso+xinghai 重复）→ 折叠后 **35 展示**（`rows_before=49 → rows_after=35`，`merge_groups=14`，`merged_duplicates=14`）。逐组：

| 日期 | 展示代表 | 证据源 | 票态（原文保留） |
|---|---|---|---|
| 2026-12-18 | xinghai ON_SALE | gso, xinghai | gso=UNKNOWN, xinghai=ON_SALE |
| 2026-12-24 | xinghai ON_SALE | gso, xinghai | gso=UNKNOWN, xinghai=ON_SALE |
| 2027-01-10 | xinghai ON_SALE | gso, xinghai | gso=UNKNOWN, xinghai=ON_SALE |
| 2027-03-06 | xinghai ON_SALE | gso, xinghai | gso=UNKNOWN, xinghai=ON_SALE |
| 2027-03-27 | xinghai ON_SALE | gso, xinghai | gso=UNKNOWN, xinghai=ON_SALE |
| 2027-04-02 | xinghai ON_SALE | gso, xinghai | gso=UNKNOWN, xinghai=ON_SALE |
| 2027-04-17 | xinghai ON_SALE | gso, xinghai | gso=UNKNOWN, xinghai=ON_SALE |
| 2027-04-23 | xinghai ON_SALE | gso, xinghai | gso=UNKNOWN, xinghai=ON_SALE |
| 2027-05-05 | xinghai ON_SALE | gso, xinghai | gso=UNKNOWN, xinghai=ON_SALE |
| 2027-05-14 | xinghai ON_SALE | gso, xinghai | gso=UNKNOWN, xinghai=ON_SALE |
| 2027-06-06 | xinghai ON_SALE | gso, xinghai | gso=UNKNOWN, xinghai=ON_SALE |
| 2027-06-11 | xinghai ON_SALE | gso, xinghai | gso=UNKNOWN, xinghai=ON_SALE |
| 2027-07-09 | xinghai ON_SALE | gso, xinghai | gso=UNKNOWN, xinghai=ON_SALE |
| 2027-07-16 | xinghai ON_SALE | gso, xinghai | gso=UNKNOWN, xinghai=ON_SALE |

### 2.2 01-01 精确 F-id 已折叠
01-01 在 M4 投影层已被精确 F-id 折叠为**单行**（代表=xinghai）。sidecar 中 GSO 侧端点无对应推荐 CSV 行 → 不建边 → 该单行 `display_merged=False` 原样保留（`rows_after` 不增不减，不重复计数）。✅

### 2.3 03-14 MIXED
星海 03-14 为 MIXED（不推荐资格）→ 不在推荐 CSV；sidecar 配对中该端点无 CSV 行 → 不建边 → 仅 GSO 单行保留，`music_scope=CLASSICAL` 不变，**推荐资格不变**。✅

### 2.4 星海 ON_SALE + GSO UNKNOWN
每组代表=星海 ON_SALE；每条 `cross_source_evidence` 保留 gso=UNKNOWN 与 xinghai=ON_SALE 原文；**受测全表 `ticket_saleable` 均与自身 `ticket_status` 一致，无互覆盖**。✅

### 2.5 仅单来源事件
35=14 合并 + 21 未合并；未合并行（单源 GSO 专场/星海专场、01-01、03-14）逐行 passthrough，列值不变。✅

### 2.6 无/invalid sidecar
- 无 `--sidecar`：`dedup_applied=false`，49→49 passthrough，行内容与源 CSV 逐列一致。
- sidecar 缺失 / `schema != cross_source_matches`：同样回退，`dedup_applied=false`，不猜测。✅

### 2.7 深圳回归（GSO+星海+szbo+szso+szyyt×2，146 观测 / 117 投影 / 81 推荐）
- 合并 sidecar（6 run）仍 **16 匹配，0 触及深圳**。
- 折叠：81 → **67 展示**（=81 − 14 重复，仅 GSO×星海 14 组）。
- 深圳 32 行 → 32 行，全 `display_merged=False`，`(source, obs_id)` 身份 1:1，**0 误合并、数量无异常**。✅

### 2.8 同日同馆不同场次负例
两侧均在推荐 CSV 但 **sidecar 未判定同场**（不同场次负例不在 sidecar）→ 不建边 → 两条独立展示行，不合并（专项测试 `test_negative_same_slot_pair_...`）。✅

---

## 3. 原始事件/观测/身份/票态/资格不变性

- 折叠脚本**只读**源 M4 CSV 与 sidecar，输出仅写 `--out` 下新展示物（`m4_s3_cross_source_display.csv` + `_manifest.json`）；源 `m4_s3_recommendations.csv` / `m4_s3_manifest.json` mtime 未变（只读）。
- 不新增/删除任何 Event / Observation；`event_id`(F-id)、P-id、`latest_obs_id` 均原文保留在证据数组。
- 票态：逐成员 `ticket_status`/`ticket_label`/`ticket_saleable` 原文；代表行票态即其自身值，非推断、非复制。
- 推荐资格：`is_recommendable=1` 与 `music_scope` 在折叠前后不变（专项测试）；MIXED 夥伴不获资格；折叠只改变**展示行数**（去重同场对），不改任何行是否可推荐。

---

## 4. 测试结果

- 定向 `tests/test_fold_m4_s3_cross_source_display.py`：**11 passed**。
- 既有相关 `tests/test_cross_source_matching.py`：42 passed（不受影响）。
- 全量（repo 根）：**1627 passed / 5 failed / 3 skipped**。
- 5 failed 全为**既有、与本改动无关**（模块 grep：这些测试不 import 本脚本）：
  - `test_success_via_frozen_publisher`（既有 frozen_publisher）；
  - `test_ncpa_carries_verified_concert_hall_url`（NCPA source_url M6 修正后的既有失配）；
  - `test_v18_*` / `test_cli_subprocess_is_read_only`（GBK 子进程 stdout，Windows 既有限制）。
- **零新增失败**（1616→1627 全为新增本层测试）。

---

## 5. 边界遵守确认（任务 §五）

- ✅ 未改 Frozen Core / `models/event.py` / `pipeline/dedup.py` / identity / event lifecycle / F-id / P-id / 分类器 / 推荐资格规则 / 票务判断。
- ✅ 未自动合并或删除 Event / Observation。
- ✅ 未改任何 Adapter。
- ✅ 未改 `current_run.json`、未发布正式交付。
- ✅ 展示去重仅通过 sidecar 关系，**未放宽匹配阈值/未改匹配器**。

---

## 6. 交付物 / 等待总控验收

- 隔离验证证据：
  - `._m7_gz_display_baseline/`（GSO×星海源 M4 CSV + sidecar，16 匹配）
  - `._m7_gz_display_folded/`（`m4_s3_cross_source_display.csv` 35 行 + manifest，14 组）
  - `._m7_gz_sz_display_folded/`（+深圳，67 展示行，深圳 32 无合并）
- 新增脚本 `scripts/fold_m4_s3_cross_source_display.py`、新增测试 `tests/test_fold_m4_s3_cross_source_display.py`。
- **未自行发布正式交付**；等待总控验收后再接入正式链路/发布。
