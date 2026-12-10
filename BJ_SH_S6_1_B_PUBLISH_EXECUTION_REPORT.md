# BJ-SH-S6-1-B — 北京音乐厅并入主推荐链：单次执行报告

- 日期：2026-11-22 17:46 (+08)
- 授权：按 S6-1-A 预检报告执行**一次**重建与发布（非冻结/非长期调度）。
- 结果：**执行成功，与新交付一致，无异常/无偏差，源数据未改动。**
- 交付报告：`BJ_SH_S6_1_B_PUBLISH_EXECUTION_REPORT.md`（本报告）。

---

## 1. 执行前确认（S6-1-B §2 逐项）

| 预检项 | 确认 |
|---|---|
| `today=2026-11-22` | ✅ 19:46:59 前确认，发布中使用 `today=date(2026,11,22)` |
| 输入 = 原 5 个 REAL_RUNTIME NDJSON + BMH = 6 个 | ✅ 6 个文件均存在 |
| BMH source token = `北京音乐厅` | ✅ manifest 显示 `('北京音乐厅','REAL_RUNTIME')` |
| 6 个 run_id 唯一 | ✅ `e52edf…/fee84d…/d8e546…/89e0a5…/6a33e1…/f88936…` 全唯一，`run_id_conflicts={}` |
| 新交付目录不存在 | ✅ 发布前 `M4_S3_RUNS/` 仅历史 `20261117-203108-778093` |
| 历史 11-17 交付保留 | ✅ 发布后仍在 |
| 发布目标 = 隔离根，不误改其他项目根 | ✅ 走 `publish()` 接缝，`root=m4_s5_s1_root_sIVxcE` |

---

## 2. 实际执行命令

按预检 §10 唯一建议命令，通过冻结 `publish_m4_s3_current.publish()` 接缝（与 11-17 的 `publish_driver.py` 同构），**未新建/修改任何源码文件**（以进程内 Python 调用执行）：

```
publish(
    inputs=[
        (…input/szyyt-e52edf…ndjson,        "szyyt",            "REAL_RUNTIME"),
        (…input/szyyt-fee84d…ndjson,        "szyyt",            "REAL_RUNTIME"),
        (…input/szso-d8e546…ndjson,         "szso",             "REAL_RUNTIME"),
        (…input/meet-in-shanghai-….ndjson,  "meet-in-shanghai", "REAL_RUNTIME"),
        (…input/szbo-6a33e1…ndjson,         "szbo",             "REAL_RUNTIME"),
        (.beijing_music_hall_run_20261122/_____-f8893688….ndjson, "北京音乐厅", "REAL_RUNTIME"),
    ],
    root=Path("…/m4_s5_s1_root_sIVxcE"),
    today=date(2026, 11, 22),
    # delivery_id 不传 -> 自动唯一时间戳
)
```

- 单进程、串行执行。
- 未重新采集，未访问网络。
- 未修改源码/配置/Frozen Core/Event Schema/dedup/recommendation_filter。
- 未覆盖/清理任何既有产物；未重试。

---

## 3. 运行结果

**PUBLISHED `delivery_id=20261122-174659-609617`** → 指针原子更新到 `m4_s5_s1_root_sIVxcE/M4_S3_CURRENT/current_run.json`。

**新交付路径**：`m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261122-174659-609617/`
- `m4_s3_manifest.json`
- `m4_s3_recommendations.csv`
- `inputs/`（6 个 NDJSON 拷贝）

**指针路径**：`m4_s5_s1_root_sIVxcE/M4_S3_CURRENT/current_run.json`
- `delivery_id=20261122-174659-609617`，`local_today=2026-11-22`，`csv_path=M4_S3_RUNS/20261122-174659-609617/m4_s3_recommendations.csv`

**manifest 关键值**：`rebuild=PASS`；`runs_rebuilt=6`（5 深圳/上海 + 1 BMH）；`observations=417`（410+7）；`events_projected=389`；`recommendable_rows=35`；`status_counts={'OUTSIDE_WINDOW':21,'INCLUDED':14}`；`run_id_conflicts={}`；`cross_source_fid_groups=0`；`local_today=2026-11-22`。

---

## 4. 北京 / 上海 / 深圳推荐数量（与预检对照）

### 4.1 北京：3 条（✅ 全部 INCLUDED）
| event_date | event_name | scope/status | price |
|---|---|---|---|
| 2026-11-22 | 打开音乐之门——无声之声·张楚晗音画钢琴独奏会 | CLASSICAL/VERIFIED | ¥99–399 |
| 2026-11-28 | 打开音乐之门·弦音漫游·马魏家小提琴音乐会 | CLASSICAL/VERIFIED | ¥99–499 |
| 2026-12-19 | 乐见古典·盛原演绎勃拉姆斯晚期钢琴作品独奏音乐会 | CLASSICAL/VERIFIED | ¥99–499 |

### 4.2 上海：0（✅ 保持 0）
`meet-in-shanghai` 真实 recommendable=0，且上海音乐厅/sso 未入输入集 → INCLUDED 上海 = 0。

### 4.3 深圳：11（✅ 原 10 保留 + 1 新增窗口进入）
- 原 10 条（11-22~12-12）**全部保留**；
- 新增进入 1 条：`2026-12-18 深圳交响乐团2026-2027乐季——醇…`（预检 §7.3 精确预测的窗口上界 12-17→12-22 带来的进入）；
- 深圳 INCLUDED = 11（szyyt 6 / szso 3 / szbo 2）。

**总计 INCLUDED = 14**：北京 3 + 深圳 11（上海 0）。

### 4.4 跨来源重复
- `cross_source_fid_groups=0`；BMH 为北京单源、event_id 与深圳不同集；未产生任何被合并/确认的跨来源重复。`candidate_index` 层不 merge（本发布也不执行候选索引/合并）。

---

## 5. 历史交付与源数据保持不变（✅）

历史交付 `20261117-203108-778093` 及其 `inputs/ manifest csv` 完整保留；`M4_S3_RUNS/` 现含两条历史 + 新目录。

源数据全部未变（mtime+size 与执行前快照逐字节一致）：
- 5 个输入 NDJSON：mtime=1794881655，size 367575/10256/42636/37697/45466
- BMH NDJSON：mtime=1795334691，size 6398
- BMH SQLite `beijing_music_hall.sqlite`：mtime=1795334691，size 65536

未写入/修改任何源 SQLite、审计日志或模板 NDJSON（`run()` 全程只读源，临时目录已清理）。

---

## 6. 异常或偏差

**无。** 执行结果与预检报告（BJ-SH-S6-1-A §6/§7.11）完全一致：
- 北京 3 / 上海 0 / 深圳 10→11（原 10 不丢失）；
- 新交付目录唯一、隔离，未覆盖历史；
- 指针正确指向新交付；
- 源数据未改动。

---

## 7. 结论与边界

- **本次单次重建与发布成功完成**，北京音乐厅 3 条真实可推荐事件已进入当前主推荐输出。
- 本次授权为**单次执行**，不代表正式冻结或长期调度获批；后续如需正式化/自动化，另行审批。
- 遗留/后续（非本次范围）：跨来源重复、分页(pageSize=50)、上海真实覆盖提升、分类覆盖等均未改动，仍为既有未决事项。
