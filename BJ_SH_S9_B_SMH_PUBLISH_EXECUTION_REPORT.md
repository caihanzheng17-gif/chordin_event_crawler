# BJ-SH-S9-B — 上海音乐厅（SMH）单次并入主推荐链发布执行报告

- 日期：2026-11-22 20:06 (+08)
- 授权：按 S9-A 预检 §6 唯一建议命令执行**一次**发布（`delivery_id` 自动生成，不传）。仅此一次，未启动后续阶段/未扩大采集/未处理 `--start 660` 覆盖问题。
- 结果：**发布成功，实际产物与预期一致，无异常/偏差，源数据未改动，历史交付保留。**
- 交付报告：`BJ_SH_S9_B_SMH_PUBLISH_EXECUTION_REPORT.md`（本报告）。

---

## 1. 执行前确认结果（7 项全过）

| # | 确认项 | 结果 |
|---|---|---|
| 1 | local_today = 2026-11-22 | ✅ 命令 `today=date(2026,11,22)` |
| 2 | 隔离根 `m4_s5_s1_root_sIVxcE` | ✅ `root=ISOLE`（`publish()` 接缝指定） |
| 3 | source 令牌 = `上海音乐厅` | ✅ 第 7 输入 `('…ca042f….ndjson','上海音乐厅','REAL_RUNTIME')` |
| 4 | 7 个输入 run_id 唯一 | ✅ 实际读 7 份 header：`e52edf/fee84d/d8e546/89e0a5/6a33e1/f88936/ca042f` 全唯一 |
| 5 | 新交付目录不存在、不覆盖历史 | ✅ `M4_S3_RUNS/` 仅有 11-17、11-22(174659) 两条；新 delivery 为新的自动时间戳 |
| 6 | 单进程串行 | ✅ 仅执行一次，无并行 |
| 7 | 输入与 S9-A 预检一致 | ✅ 6 现有输入（szyyt×2/szso/meet/szbo/北京音乐厅）+ SMH 第 7 输入，与 S9-A §6 完全一致 |

7 个输入文件均已确认存在（文件系统 OK）。

---

## 2. 实际执行命令

按 S9-A §6，通过冻结 `publish_m4_s3_current.publish()` 接缝（与 S6-1 同构）进程内执行；`…` 占位符用已核验的真实完整文件名解析；**未新建/修改任何源码文件**。

```
inputs = [
 (…/szyyt-e52edf….ndjson,                "szyyt",            "REAL_RUNTIME"),
 (…/szyyt-fee84d….ndjson,                "szyyt",            "REAL_RUNTIME"),
 (…/szso-d8e546….ndjson,                 "szso",             "REAL_RUNTIME"),
 (…/meet-in-shanghai-….ndjson,           "meet-in-shanghai", "REAL_RUNTIME"),
 (…/szbo-6a33e1….ndjson,                 "szbo",             "REAL_RUNTIME"),
 (…/.beijing_music_hall_run_20261122/_____-f88936….ndjson, "北京音乐厅", "REAL_RUNTIME"),
 (…/.smh_real_run_20261122/audit/_____-ca042f….ndjson,    "上海音乐厅", "REAL_RUNTIME"),  # 第 7 输入
]
pub.publish(inputs, root=…/m4_s5_s1_root_sIVxcE, today=date(2026,11,22))  # delivery_id 不传
```

- 未重新采集；未重建 SMH 真实运行数据；未改源码/配置/冻结接口/历史数据库；未二次发布。

---

## 3. 发布结果

**PUBLISHED `delivery_id=20261122-200653-154955`** → 指针原子更新。

- **新交付路径**：`m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261122-200653-154955/`
  - `m4_s3_manifest.json`、`m4_s3_recommendations.csv`、`inputs/`（7 个 NDJSON 拷贝）。
- **指针路径**：`m4_s5_s1_root_sIVxcE/M4_S3_CURRENT/current_run.json`
  - `delivery_id=20261122-200653-154955`、`local_today=2026-11-22`、`window_days=30`、`generated_at=2026-11-22T20:06:53+08:00`。

**manifest 关键值**：`rebuild=PASS`；`run_id_conflicts={}`；`runs_rebuilt=7`；`observations=429`（417+12 SMH）；`events_projected=401`；`recommendable_rows=39`；`status_counts={'OUTSIDE_WINDOW':23,'INCLUDED':16}`；`local_today=2026-11-22`；inputs 7（含 `上海音乐厅`，evidence 全 REAL_RUNTIME）。

---

## 4. 实际 INCLUDED 分布（直接读 CSV，非预期）

| 城市 | INCLUDED | 来源构成 |
|---|---|---|
| 深圳 | **11** | szyyt 6 / szso 3 / szbo 2 |
| 北京 | **3** | 北京音乐厅 3 |
| **上海** | **2** | 上海音乐厅 2 |
| **总计** | **16** | — |

**上海 INCLUDED（SMH 新增，2 条，均 ON_SALE）**：
1. **2026-11-27 四季：维瓦尔第 × 皮亚佐拉——西班牙皇家歌剧院独奏家乐团与莱蒂西亚·莫雷诺音乐会**（¥80-580 / ON_SALE）
2. **2026-12-19 大师之夜・浪漫主义的美与激情 叶甫根尼・米哈伊洛夫钢琴独奏新年音乐会**（¥100-480 / ON_SALE）

**LeYou（meet-in-shanghai）= 0**：全表无 meet-in-shanghai INCLUDED（真实 recommendable=0，如预期）。
**SMH 12-31 两场**：INCLUDED 中无；`OUTSIDE_WINDOW`（> 12-22 窗口）。

**无重复**：39 行 `(source,event_id)` 无重复。

---

## 5. SQLite / 归档 / 指针核验

- **归档**：manifest 7 输入（含 `上海音乐厅` REAL_RUNTIME）、CSV 39 行、inputs/ 7 个 NDJSON 拷贝齐全。
- **指针**：`current_run.json` 指向 `20261122-200653-154955`，日期与本次发布一致（local_today=2026-11-22）。
- **一致性**：manifest counts 与 CSV（39 行、16 INCLUDED）一致；observations 429/events 401 反映 7 源重建；SMH 4 条可推荐（2 INCLUDED + 2 OUTSIDE_WINDOW）正确投影。
- **源数据保护**：发布前后源 NDJSON/SQLite mtime+size 逐字节一致（SMH `1795345154/125726`、BMH `1795334691/6398`、5 输入 `1794881655/…`），均未改动。

---

## 6. 历史交付保护情况

`M4_S3_RUNS/` 现含三条：`20261117-203108-778093`、`20261122-174659-609617`、`20261122-200653-154955`（新）。
- 历史 11-17、11-22(174659) 交付的 `inputs/ manifest.csv` 均完整保留，未被覆盖/改动。
- 指针仅在成功发布后原子替换（旧指针对新发布前保持 `20261122-174659-609617`）。

---

## 7. 测试/核验结果

- 本阶段为发布执行，无代码/测试改动；依赖既有冻结链路（`publish()`/`run()`/`rebuild`/`recommendation_filter`）。
- 发布返回 exit 0（PUBLISHED），指针 `PASS` 门通过。
- 全部 8 项结果核验（§三）均以实际产物确认，无一依赖预期值。

---

## 8. 未解决问题

1. **SMH 采集 `--start 660` 完整目录覆盖未证实**（可能漏 id<660 事件）——S9-B 授权明确**不处理**此问题，仅记录（非本发布新增）。
2. SMH 2 场 12-31 新年音乐会在窗为 OUTSIDE_WINDOW（设计行为，非本次问题）；待 `today` 后移进入窗口后可在后续发布入选。
3. 当前共 3 条历史/当前交付并存；`current_run.json` 指向最新（S9-B）。老交付保留但不再被消费指针引用。

---

## 9. 最终结论

**PASS**

- **真实并入成功**：SMH 作为第 7 输入并入主推荐链，新交付 `20261122-200653-154955` 成功生成、指针正确更新。
- **实际 INCLUDED = 16**（北京 3 / 深圳 11 / **上海 2**）；LeYou 上海仍 0；SMH 12-31 两场在窗外（符合窗口规则）。
- 归档/SQLite/指针一致；源 NDJSON/SQLite 未改动；历史 11-17 与 11-22(174659) 交付完整保留；无重复。
- 仅执行一次发布，未启动后续阶段、未扩大采集、未处理 `--start 660` 覆盖问题。

**边界声明**：本授权仅允许一次 S9-B 发布。完成后已停止，未启动 S9-C 或任何后续阶段，等待 ChatGPT 独立审阅。
