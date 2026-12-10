# BJ-SH-S9-A — 上海音乐厅（SMH）并入主推荐链前只读预检

- 日期：2026-11-22
- 性质：**只读预检**（按 S8-C 通过后的既定流程，参照北京音乐厅 S6-1-A 预检做法）。未访问网络、未执行重建/发布、未复制/移动/修改任何 NDJSON、未修改代码/配置/manifest/数据库、未覆盖历史交付，未改动 Frozen Core/Event Schema/dedup/identity/recommendation_filter，未接入其他新来源；未以哈希/文件指纹验收。
- 依据：S8-C 审计（PASS）+ S8-B SMH 真实运行（PASS_WITH_CONCERNS）；当前主链交付 `20261122-174659-609617`。
- 结论：**READY_WITH_CONCERNS**（详见 §9）。本任务**不执行**发布；仅给出预检结论，待单独授权后再执行。

---

## 1. 当前主推荐链路结构与 SMH 接入点

- **重建/发布入口**：`scripts/publish_m4_s3_current.py` → `publish(inputs, root, today=None, delivery_id=None)`，复用 `run_m4_s3_recommendations.run()`（temp 目录 rebuild → 冻结 `recommendation_filter` → 写 CSV+manifest）+ 自动唯一 `delivery_id`（时间戳）→ 新建 `M4_S3_RUNS/<id>/`（已存在则 code=3 拒绝）；原子替换 `M4_S3_CURRENT/current_run.json`。
- 每个输入为 `(ndjson_path, source, evidence_level)`；`source` 须与 NDJSON/SQLite 的 `observations.source` 一致（决定 `evidence_level` 映射与 CSV `source` 列）。
- **当前交付** `20261122-174659-609617`：**6 输入**（szyyt×2/szso/meet-in-shanghai/szbo + 北京音乐厅 BMH）。产出 14 INCLUDED（北京 3 + 深圳 11）。`local_today=2026-11-22`。
- **SMH 接入** = 在第 6 输入基础上**追加 SMH 第 7 输入**（`source=上海音乐厅`，REAL_RUNTIME），一次新 publish。

---

## 2. SMH NDJSON 可消费性判断（✅ 可以）

`.smh_real_run_20261122/audit/_____-ca042fbce7bd45889e2bd77a10afd00e.ndjson` 与既有输入（BMH/SZBO）结构比对（实际读取）：

| 属性 | SMH | BMH(ref) | SZBO(ref) |
|---|---|---|---|
| row_types | run_header/event/run_meta | 同 | 同 |
| schema_version | 1 | 1 | 1 |
| meta.outcome | ok_with_output | ok_with_output | ok_with_output |
| event 行数 | 12 | 7 | 9 |

- 格式同构 → `run()` 的 `copyfile` + `sqlite_store.rebuild` 可直接消费。
- **run_id 唯一性门**：7 个潜在输入（6 现有 + SMH）run_id 全唯一（含 SMH `ca042f…`）→ `inspect_inputs` 通过，不会 `STOPPED_RUN_ID_CONFLICT`。
- **source 识别**：SMH 的 `observations.source = 上海音乐厅`；故新增输入 `source` 参数必须用 `上海音乐厅`（evidence=`REAL_RUNTIME`）。
- **跨来源 F-id**：SMH 为上海、event_id 与现有来源不同集 → 无 F-id 冲突（`cross_source_fid_groups` 仅信息性，不阻断）。`city=上海∈CITY_TZ`，不会因城市被 NEEDS_REVIEW。

---

## 3. 预期推荐结果（today=2026-11-22，窗口 [11-22, 12-22]）

| 城市 | 来源 | 现有/新增 | INCLUDED 预期 |
|---|---|---|---|
| 北京 | 北京音乐厅 BMH | 现有 | **3**（张楚晗 11-22/马魏家 11-28/盛原 12-19，不变） |
| 深圳 | szyyt/szso/szbo | 现有 | **11**（原 10 保留 + 12-18 醇享勃兰登堡，不变） |
| **上海** | **SMH（新增）** | 新增 | **2**（11-27 四季维瓦尔第×皮亚佐拉、12-19 大师之夜） |
| 上海 | LeYou（meet-in-shanghai） | 现有 | 0（真实 recommendable=0，不变） |

- **预计总 INCLUDED = 16**（北京 3 + 深圳 11 + 上海 2）。
- SMH 其余 10 条：2 条（12-31 新年音乐会×2）OUTSIDE_WINDOW（>12-22）；8 条非 recommendable（NON_CLASSICAL/MIXED/NEEDS_CHECK）→ 不进推荐。
- **历史交付不受影响**：新增第 7 输入只做新重建，BMH/SM 深圳等既有可推荐事件与资格不变（接口只读源、temp rebuild，不写源）。

---

## 4. 新交付输出目录（隔离）与冲突检查

- **目标根**：`m4_s5_s1_root_sIVxcE`（与当前交付、消费指针同位）。
- **新归档目录**：`m4_s5_s1_root_sIVxcE/M4_S3_RUNS/<新 delivery_id>/`（自动时间戳，如 `20261122-HHMMSS-ffffff`）。
- **隔离性（满足）**：`M4_S3_RUNS/` 现有 `20261117-203108-778093`、`20261122-174659-609617` 两条历史；新 delivery_id 为**新的唯一时间戳**，不与历史冲突；`publish()` 第 3b 步对已存在目录**拒绝**（绝不覆盖）。新发布成功前历史交付与 `current_run.json` 保持原样，成功后才原子替换指针。

---

## 5. 是否需要修改代码——最小发布方案（不修改代码）

**判断：不修改任何代码即可并入 SMH。**
- 走 `publish()` 接缝（与 S6-1 一致）：复用现有 6 输入 + 追加 SMH NDJSON；
- `source="上海音乐厅"`、`evidence_level="REAL_RUNTIME"`；
- `root="m4_s5_s1_root_sIVxcE"`；`today=2026-11-22`；
- 不传 `delivery_id`（自动唯一）。
- 现 harness/CLI 无需改动（CLI `main()` 硬编码 project ROOT，故照 S6-1 走 `publish()` 接缝指定隔离根）。

---

## 6. 唯一建议执行命令

（**本任务不执行**；仅供明确授权后按此执行。）

```
PYTHONUTF8=1 python3 -c "
import sys; from datetime import date; from pathlib import Path
sys.path.insert(0, r'<repo>/scripts')
import publish_m4_s3_current as pub
ROOT=Path(r'<repo>'); ISOL=ROOT/'m4_s5_s1_root_sIVxcE'; JIN=ROOT/'.m4_s3_s4_joint_validation_20261117/input'
inputs=[
 (JIN/'szyyt-e52edf…ndjson','szyyt','REAL_RUNTIME'),
 (JIN/'szyyt-fee84d…ndjson','szyyt','REAL_RUNTIME'),
 (JIN/'szso-d8e546…ndjson','szso','REAL_RUNTIME'),
 (JIN/'meet-in-shanghai-….ndjson','meet-in-shanghai','REAL_RUNTIME'),
 (JIN/'szbo-6a33e1…ndjson','szbo','REAL_RUNTIME'),
 (ROOT/'.beijing_music_hall_run_20261122/_____-f88936….ndjson','北京音乐厅','REAL_RUNTIME'),
 (ROOT/'.smh_real_run_20261122/audit/_____-ca042f….ndjson','上海音乐厅','REAL_RUNTIME'),  # ← 新增第 7 输入
]
pub.publish(inputs, root=ISOL, today=date(2026,11,22))  # delivery_id 不传
"
```

（不传 `delivery_id` → 自动唯一时间戳目录，隔离于历史交付。）

---

## 7. 是否修改 SQLite / 审计 / 其他持久数据

**不会破坏性修改任何源持久数据。**
- `run()`：输入 NDJSON 仅 `copyfile` 到临时目录，`rebuild` 写入临时 SQLite，结束后删除 → **不写源 NDJSON/SQLite/audit_log**。
- `publish()`：只**新建** `M4_S3_RUNS/<新 id>/`（CSV/manifest/inputs 拷贝）并**原子替换** `current_run.json`；不动历史归档、不动任何运行目录。
- SMH 运行目录 `.smh_real_run_20261122/` 只读/拷贝，不改写；BMH/其他运行目录不被改写。
- 唯一更新的持久对象 = 新交付归档 + `current_run.json` 指针（仅当 `rebuild==PASS` 且成功才原子替换）；历史 11-17 / 11-22 交付完整保留。

---

## 8. 覆盖风险

1. **`today` 基准**：须 `today=2026-11-22`（或 ≥11-19）以含 12-19；若用更晚的真实本地日，需重核窗口（12-19 在 `today≤12-19` 且在 `today≤12-22-…` 前均可在窗）。建议沿用 `2026-11-22` 对齐 SMH 采集日。
2. **隔离根 pointer**：必须发布到 `m4_s5_s1_root_sIVxcE`（走 `publish()` 接缝），否则与消费指针错位（CLI `main()` 写 project ROOT）。
3. **source 令牌**：SMH 输入 `source` 必须为 `上海音乐厅`。
4. **单进程串行**：勿与其他 publish 并行（指针 last-writer-wins）。
5. **跨来源**：SMH 为上海单源，无新增被确认的跨来源重复；候选提示层维持现状（不确认/不 merge）。

---

## 9. 最终结论

**READY_WITH_CONCERNS**

- **READY 依据**：SMH NDJSON 与既有输入**结构同构、可直接消费**；7 个输入 run_id 全唯一（门通过）；`city=上海∈CITY_TZ`；SMH 2 条真实 INCLUDED（11-27、12-19）可在 today=2026-11-22 进入推荐；**无需修改任何代码**（追加一个输入即可）；新交付目录为唯一时间戳、与历史隔离、无覆盖；发布非破坏性（只新建归档+原子替换指针）。
- **CONCERNS（非阻断，执行前确认）**：
  1. `today` 须为 `2026-11-22`（含 12-19 在窗；12-31 两场 OUTSIDE_WINDOW 不入选）。
  2. 必须发布到隔离根 `m4_s5_s1_root_sIVxcE`（走 `publish()` 接缝）。
  3. SMH `source` 令牌须为 `上海音乐厅`。
  4. 单进程串行；不覆盖历史 11-17/11-22 交付。
  5. SMH 采集 `--start 660` 完整目录覆盖未证实（可能漏 id<660 事件；不影响已得 12 条的正确性）。

**明确：本任务仅授权预检，未授权发布/重建/修改。** 待单独授权后再按 §6 命令执行一次发布（预期总 INCLUDED = 16：北京 3 / 深圳 11 / 上海 2）。
