# BJ-SH-S6-1-A — 北京音乐厅数据并入主推荐链前只读预检

- 日期：2026-11-22
- 性质：纯只读预检。**未执行推荐重建**，未运行真实网络采集，未复制/移动/修改任何 NDJSON，未修改代码/配置/manifest/数据库，未覆盖历史交付，未触碰 Frozen Core / Event Schema / dedup / identity / recommendation_filter，未接入其他新来源；未以哈希/文件指纹验收。
- 结论：**READY_WITH_CONCERNS**（详见 §7）。

---

## 1. 当前主推荐链路结构

**主推荐重建入口（唯一）：`scripts/run_m4_s3_recommendations.py`**
- `run(inputs, output_dir, today)`：对输入 NDJSON 集合：① `m4s2.inspect_inputs` 做 **run_id 唯一性门** + 跨来源 F-id 证据表；② 复制 NDJSON 到 **临时目录**；③ `sqlite_store.rebuild` → 临时 SQLite；④ 读可推荐行（`is_recommendable=1`）；⑤ `recommendation_filter.filter_recommendations(rows, today)` 应用产品过滤；⑥ 写 `m4_s3_recommendations.csv`（22 列）+ `m4_s3_manifest.json`。临时目录 `finally` 删除。
- **CLI `main()`**：`--input source=evidence_level=path`（可重复）；`--output-dir`（默认 `M4_S3_validation_output`）；`today=rf.local_today("深圳")`。

**发布层（稳定交付）：`scripts/publish_m4_s3_current.py`**
- `publish(inputs, root, today=None, delivery_id=None)`：生成唯一 `delivery_id`（时间戳）→ **新建** `M4_S3_RUNS/<delivery_id>/`；已存在则**拒绝覆盖**（code 3）；复用 `rm.run()`；gated on `rebuild=="PASS"`；拷贝输入 NDJSON 到 `<delivery_id>/inputs/`；原子写 `M4_S3_CURRENT/current_run.json`（`os.replace`）。
- **消费者**：`scripts/read_m4_s3_current.py` 读 `<root>/M4_S3_CURRENT/current_run.json`（带越界校验），指向 CSV/manifest/inputs。

**隔离根**：历史真实交付（11-17）与消费指针位于**隔离根 `m4_s5_s1_root_sIVxcE`**（由 `publish_driver.py` 调 `publish(..., root=ISOLATED, ...)` 创建）。CLI `main()` 硬编码 project ROOT，**不**指向隔离根。

---

## 2. 当前 11-17 交付的 5 个 NDJSON 输入及来源

交付 `20261117-203108-778093`（`current_run.json` / manifest 确认，evidence=REAL_RUNTIME）：

| source | NDJSON 路径（`.m4_s3_s4_joint_validation_20261117/input/`） |
|---|---|
| szyyt | `szyyt-e52edf8d377648918cbdf0a025abd492.ndjson` |
| szyyt | `szyyt-fee84db60d22424abd18b174f69c69dd.ndjson` |
| szso | `szso-d8e546d89f7d4b60891698c2a156d9f8.ndjson` |
| meet-in-shanghai | `meet-in-shanghai-89e0a5d9453a49e4a754eb2fbae8fb55.ndjson` |
| szbo | `szbo-6a33e1cb2c43423c8ba0888d10b24ceb.ndjson` |

产出：32 推荐行 / 10 条 INCLUDED（全部 city=深圳）。`local_today=2026-11-17`。

---

## 3. BMH NDJSON 可消费性判断

**BMH NDJSON 可被现有重建入口直接读取（判断：可以）。**

`.beijing_music_hall_run_20261122/_____-f8893688e4b8419f8efed614cb75a6cb.ndjson` 与既有 5 个输入做结构比对（只读）：

| 属性 | BMH | SZBO(ref) | SZSO(ref) |
|---|---|---|---|
| row_types | run_header/event/run_meta | 同 | 同 |
| schema_version | 1 | 1 | 1 |
| run_header.status | STARTED | STARTED | STARTED |
| meta.outcome | ok_with_output | ok_with_output | ok_with_output |
| event 行数 | 7 | 9 | 13 |

- 格式完全同构 → `run()` 的 `shutil.copyfile` + `sqlite_store.rebuild` 可像消费既有输入一样消费它。
- **run_id 唯一性门**：6 个潜在输入（5 现有 + BMH）run_id 全部唯一（含 BMH `f8893688…`），`inspect_inputs` 冲突门**通过**，不会 `STOPPED_RUN_ID_CONFLICT`。
- **跨来源 F-id**：BMH 为北京、city=北京，event_id 与现有深圳来源不同集 → 不产生 F-id 冲突；manifest 的 `cross_source_fid_groups` 仅信息性，不阻断。
- **source 识别**：SQLite `observations.source` 对 BMH = `北京音乐厅`；故新增输入的 source 参数**必须**用 `北京音乐厅`，否则 `evidence_level` 查表失效（CSV `source` 列取 SQLite 值）。

---

## 4. 来源识别 / 城市过滤 / 窗口过滤 / 去重 / 输出流程（逐项核验）

- **来源识别**：`read_recommendable_rows` 按 `o.source`（SQLite）+ 输入 `source` 参数映射 `evidence_level`。BMH → `北京音乐厅`+`REAL_RUNTIME`。
- **城市过滤**：`recommendation_filter.CITY_TZ` 含 `北京`→`Asia/Shanghai`（line 54）。`city=北京` 不算未知城市，不会 NEEDS_REVIEW。
- **窗口过滤**：`[today, today+30]` 闭区间（line 219）。见 §6 的 `today` 敏感性。
- **去重/同场**：`run()` 不做跨源 merge；`candidate_index` 仅候选不确认；`events.is_recommendable` 为冻结资格。BMH 3 条与深圳事件不同城不同 F-id → 无新增跨来源重复候选（北京单源）。**本步骤不执行候选/合并，无 dedup/identity 变更。**
- **输出**：22 列 CSV + manifest 写进 `output_dir`（新交付归档），不写回任何源 NDJSON/源 SQLite（全程临时目录，只读源）。

---

## 5. 是否需要修改代码——最小发布方案（不修改代码）

**判断：不修改任何代码，即可并入 BMH。** 现有 `publish(inputs, root, today=None, delivery_id=None)` 接缝已支持「新增一个输入文件 + 指定隔离根 + 指定 today」。

**最小发布方案（无代码改动，仅新增 BMH 这一个输入）：**
- 复用既有 5 个输入（`.m4_s3_s4_joint_validation_20261117/input/`）+ 新增 BMH NDJSON（`.beijing_music_hall_run_20261122/_____-….ndjson`）作为第 6 个输入；
- `source="北京音乐厅"`、`evidence_level="REAL_RUNTIME"`；
- 发布到**隔离根 `m4_s5_s1_root_sIVxcE`**（与历史交付、消费指针同位）——这与 11-17 的 `publish_driver.py` 做法一致，走 `publish()` 接缝（CLI `main()` 硬编码 project ROOT，不用于隔离根）。
- 不限 `delivery_id`（自动唯一时间戳）。

> 若走 CLI（`publish_m4_s3_current.py main()`），会写到 project ROOT 的 `M4_S3_RUNS/` 与 `M4_S3_CURRENT/`，**与消费方所用的隔离根指针不同**——故推荐走 `publish()` 接缝（隔离根），同上文。

---

## 6. 新交付输出目录（隔离）与冲突检查

- **目标根**：`m4_s5_s1_root_sIVxcE`。
- **新归档目录**：`m4_s5_s1_root_sIVxcE/M4_S3_RUNS/<新 delivery_id>/`（自动时间戳，如 `20261122-HHMMSS-ffffff`）。
- **隔离性（满足）**：`M4_S3_RUNS/` 现有且仅有历史归档 `20261117-203108-778093/`；新 delivery_id 为**新的唯一时间戳**，不与历史冲突；`publish()` 第 3b 步在已存在时**拒绝**（绝不覆盖）。历史交付与 `M4_S3_CURRENT/current_run.json` 在新发布成功前**保持原样**，成功后才原子替换指针。
- **新输出目录当前状态**：任何未来时间戳目录均尚不存在 → 无覆盖风险。若人为显式指定一个已存在的 `--delivery-id`，`publish()` 会 **code=3 拒绝**。

---

## 7. 预期推荐结果

### 7.1 北京：应出现 3 条
`today=2026-11-22`（BMH 采集日/当前本地日）窗口 `[11-22, 12-22]`：
- 张楚晗 2026-11-22（边界，today）→ **INCLUDED**
- 马魏家 2026-11-28 → **INCLUDED**
- 盛原 2026-12-19（≤12-22）→ **INCLUDED**
三者 `data_status=VERIFIED`、`music_scope=CLASSICAL`、`ticket=ON_SALE`、city=北京∈CITY_TZ、无跨界艺人命中 → **均 INCLUDED，北京 3 条**。

> ⚠️ **today 敏感性（关键 concern）**：盛原 12-19 在窗 iff `today ≥ 2026-11-19`。若沿用旧 `today=2026-11-17`（窗口 `[11-17,12-17]`），盛原 12-19 → **OUTSIDE_WINDOW**，只剩北京 2 条。**必须用 `today ≥ 2026-11-19`（推荐 `2026-11-22` = BMH 采集日，或省略 `--today` 用当前本地日）才能获 3 条。**

### 7.2 上海：仍为 0
新输入集 = 5 现有 + BMH，**不含**上海音乐厅 / sso 的 NDJSON（两者仅离线 fixture，未真实运行）。LeYou（meet-in-shanghai）真实 330 obs 但 `recommendable=0` → **上海 INCLUDED 仍为 0**。

### 7.3 深圳：原有推荐不受损（含 1 条窗口边缘进入）
以 `today=11-22` 重算（窗口 `[11-22,12-22]`）：
- 现有 10 条深圳 INCLUDED（11-22~12-12）**全部仍在窗**（无一条丢失）；
- 另有 1 条原 OUTSIDE（12-18 深圳交响·醇享勃拉姆斯）因窗口上界 12-17→12-22 而 **进入 INCLUDED**；
- ⇒ 深圳 INCLUDED 约 **10→11**。推荐资格集（`is_recommendable`）不变，仅窗口过滤结果随 `today` 前移而扩展。

### 7.4 是否可能跨来源重复
- 北京:BMH 单源（无第二北京真实来源），无北京跨源候选。
- 深圳内部候选（szso↔szyyt 等）为**既有**现象，计入后不新增/不合并（`candidate_index` 不确认、不 merge）。
- 上海数据不在候选路径中新增。
- ⇒ **本次重建不产生任何被确认/合并的跨来源重复**；仅候选提示层面维持现状。

---

## 8. 是否修改 SQLite / 审计日志 / 其他持久数据

**不会破坏性修改任何源持久数据。**
- `run()`：输入 NDJSON 仅 `copyfile` 到**临时目录**，`rebuild` 写入**临时 SQLite**，结束后 `rmtree`——**不写源 NDJSON、不写源 SQLite、不写 audit_log**。
- `publish()`：只**新建** `M4_S3_RUNS/<新 id>/`（CSV/manifest/inputs 拷贝）并**原子替换** `M4_S3_CURRENT/current_run.json`；不动历史归档、不动任何运行目录的 NDJSON/SQLite。
- BMH 运行目录 `.beijing_music_hall_run_20261122/` 只被读取/拷贝，**不被改写**。
- 唯一被更新的持久对象 = 新交付归档 + `current_run.json` 指针（且仅当 `rebuild==PASS` 且成功才原子替换）。历史 11-17 交付完全保留。

---

## 9. 覆盖风险

1. **today 基准风险（主要）**：若 `today` 取旧 11-17，盛原 12-19 出窗 → 北京只得 2 条。须 `today≥2026-11-19`（推荐 `2026-11-22`）。
2. **隔离根 vs project ROOT 指针错位**：若误走 CLI `publish_m4_s3_current.py main()`，会写到 project ROOT 的 `M4_S3_CURRENT/`，与消费方所用隔离根指针不同 → 消费无效（不破坏，但未达目的）。须走隔离根的 `publish()` 接缝。
3. **source 令牌**：BMH 输入 `source` 必须为 `北京音乐厅`（与 NDJSON/SQLite 一致），否则 `evidence_level` 显示 UNKNOWN（不影响内容，仅证据标注）。
4. **发行动态数据**：BMH 3 条事件日期为真实当期（11-22/11-28/12-19），随真实时间推移逐条出窗；本次预检只保证「当下发布 ≈ 11-22 上下文」成立。若数日后才发布，需复核窗口。
5. **并发约束**：publisher 为单进程串行设计；发布时不得与其他 publish 并行（否则指针 last-writer-wins）。

---

## 10. 唯一建议执行命令（如果能够确定）

因发布须落到隔离根 `m4_s5_s1_root_sIVxcE`（与历史交付/消费指针同位），推荐走 `publish()` 接缝——即**新建一个与 `publish_driver.py` 同构的一次性只读驱动**，内容等价于：

```
publish(
    inputs=[
        (".m4_s3_s4_joint_validation_20261117/input/szyyt-e52edf…ndjson", "szyyt", "REAL_RUNTIME"),
        (".m4_s3_s4_joint_validation_20261117/input/szyyt-fee84d…ndjson", "szyyt", "REAL_RUNTIME"),
        (".m4_s3_s4_joint_validation_20261117/input/szso-d8e546…ndjson",  "szso",  "REAL_RUNTIME"),
        (".m4_s3_s4_joint_validation_20261117/input/meet-in-shanghai-….ndjson", "meet-in-shanghai", "REAL_RUNTIME"),
        (".m4_s3_s4_joint_validation_20261117/input/szbo-6a33e1…ndjson",  "szbo",  "REAL_RUNTIME"),
        (".beijing_music_hall_run_20261122/_____-f8893688….ndjson", "北京音乐厅", "REAL_RUNTIME"),   # ← 唯一新增
    ],
    root=Path("…/m4_s5_s1_root_sIVxcE"),
    today=date(2026, 11, 22),          # today≥2026-11-19 方含盛原 12-19
    # delivery_id 不传（自动唯一时间戳，与历史隔离）
)
```

（不传 `delivery_id` → 自动生成新唯一目录，规避覆盖；`today` 显式 `2026-11-22` 以确保 3 条北京在窗且深圳不丢。）

> 本任务**不执行**该命令；仅给出该命令作为明确授权后的一次性发布方式。

---

## 11. 最终结论

**READY_WITH_CONCERNS**

- **READY 依据**：BMH NDJSON 与既有 5 输入**结构同构、可直接消费**；6 个输入 run_id 全唯一（门可通过）；`city=北京` 通过城市过滤；BMH 3 条真实可推荐可在 `today≥2026-11-19` 下全部 INCLUDED；新增一个输入即可，**无需修改任何代码**；新交付目录为**新唯一时间戳**，与 11-17 历史归档隔离、无覆盖；发布非破坏性（只新建归档+原子替换指针，不动任何源 SQLite/审计/NDJSON）。
- **CONCERNS（非阻断，执行前须满足）**：
  1. **`today` 必须 ≥2026-11-19（推荐 2026-11-22）**，否则盛原 12-19 出窗 → 北京只得 2 条。
  2. 必须发布到**隔离根 `m4_s5_s1_root_sIVxcE`**（走 `publish()` 接缝，非 CLI `main()`），否则指针与消费者错位。
  3. BMH 输入 `source` 令牌须为 `北京音乐厅`。
  4. 单进程串行发布，勿与其他 publish 并行。

在明确授权并满足上述 4 点后，可安全执行一次新重建，预期：北京 INCLUDED 3、上海 INCLUDED 0、深圳 INCLUDED 约 10→11（原 10 不丢失）、无新增被确认的跨来源重复。
