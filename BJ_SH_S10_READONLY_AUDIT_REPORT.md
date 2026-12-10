# BJ-SH-S10 — 最新主推荐链只读审计报告

- 日期：2026-11-22
- 性质：**独立只读审计**。未重新采集、未重建 SQLite、未再次发布、未修改/清理/覆盖任何源码/配置/数据库/历史产物、未修复问题；仅读取源码/SQLite 产物/manifest/归档/指针。发现的问题只记录不修复。
- 审计对象：delivery_id=`20261122-200653-154955`，local_today=`2026-11-22`，指针 `M4_S3_CURRENT/current_run.json`。
- 结论：**PASS**（见 §7）。

---

## 1. 审计对象

- 当前发布指针：`m4_s5_s1_root_sIVxcE/M4_S3_CURRENT/current_run.json`
- 交付归档：`m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261122-200653-154955/`
- 消费/查询入口：`scripts/read_m4_s3_current.py`（现有入口，未自行开发新接口、未改代码）

---

## 2. 实际读取的文件及数据

- `current_run.json`（指针）
- `20261122-200653-154955/m4_s3_manifest.json`（7 输入、counts、status_counts）
- `20261122-200653-154955/m4_s3_recommendations.csv`（39 行）
- `20261122-200653-154955/inputs/`（7 个 NDJSON 拷贝）
- 历史交付 `20261117-203108-778093/`、`20261122-174659-609617/`（存在性/内容）
- 通过 `read_m4_s3_current.py --root m4_s5_s1_root_sIVxcE` 读取当前交付（status OK）
- 源 NDJSON/SQLite 快照（未改动核对）

---

## 3. 发布一致性（S10-1）— ✅

| 项 | 实测 | 结果 |
|---|---|---|
| 1 指针指向最新交付 | `current_run.json.delivery_id = 20261122-200653-154955` | ✅ |
| 2 delivery_id 一致 | 指针 == 归档目录名 `20261122-200653-154955` | ✅ |
| 3 manifest 含 7 输入 | 7 输入（szyyt×2/szso/meet/szbo/北京音乐厅/上海音乐厅），全 REAL_RUNTIME | ✅ |
| 4 7 输入均有归档 | `inputs/` 7 个文件；**归档 basename 集合 == manifest 输入 basename 集合** | ✅ |

`run_id_conflicts={}`，`rebuild=PASS`。

---

## 4. 数据一致性（S10-2）— ✅

| 项 | 实测 | 结果 |
|---|---|---|
| 1 SQLite 与发布归档一致 | 发布链以 temp SQLite 重建后落成归档 CSV+manifest（temp 按设计删除）；**CSV 39 行 == manifest recommendable_rows=39；INCLUDED 16 == manifest INCLUDED=16**；observations=429/events=401 与 7 源重建一致 | ✅ |
| 2 INCLUDED 总数 = 16 | CSV 实际 16 | ✅ |
| 3 北京 3 / 深圳 11 / 上海 2 | 实际 by-city Counter：北京 3、深圳 11、上海 2 | ✅ |
| 4 无重复 (source,event_id) | 39 行 `(source,event_id)` 无重复 | ✅ |
| 5 历史交付保留 | `20261117-203108-778093`、`20261122-174659-609617` 均在，内容完整 | ✅ |

（注：publish 的 temp SQLite 是瞬时工作库，落成持久产物是归档 CSV+manifest；审计以持久归档 + 消费入口为准，二者一致。）

---

## 5. 两场 SMH 演出的推荐查询结果（S10-3）— ✅

经现有读取入口 `read_m4_s3_current.py`（status OK）暴露的当前 CSV 查询：

**① 2026-11-27 四季：维瓦尔第×皮亚佐拉——西班牙皇家歌剧院独奏家乐团与莱蒂西亚·莫雷诺音乐会**
- date=2026-11-27, time=19:30；city=上海, venue=上海音乐厅
- price=¥80-580, ticket=ON_SALE
- music_scope=CLASSICAL, data_status=VERIFIED, is_recommendable=1
- recommendation_status=**INCLUDED**, evidence=REAL_RUNTIME
- source_url=`https://www.shanghaiconcerthall.com.cn/showDetails?id=699`

**② 2026-12-19 大师之夜・浪漫主义的美与激情 叶甫根尼・米哈伊洛夫钢琴独奏新年音乐会**
- date=2026-12-19, time=19:30；city=上海, venue=上海音乐厅
- price=¥100-480, ticket=ON_SALE
- music_scope=CLASSICAL, data_status=VERIFIED, is_recommendable=1
- recommendation_status=**INCLUDED**, evidence=REAL_RUNTIME
- source_url=`https://www.shanghaiconcerthall.com.cn/showDetails?id=669`

**3.5 推荐资格**：两场均 `VERIFIED AND CLASSICAL AND rec=1` 且日期在 `[2026-11-22, 2026-12-22]` 窗内 → 符合现有推荐资格（INCLUDED）。

**北京/深圳稳定性**：以先前交付 `20261122-174659-609617` 对比——
- 先前北京+深圳 INCLUDED = 14；本次 = 14；
- **丢失：NONE；新增（北京/深圳）：NONE** → 原深圳 11 + 北京 3 推荐结果不受 SMH 并入影响，仅净增上海 2。

---

## 6. 发现的问题及限制

1. **SQLite 瞬时工作库**：publish 的 temp SQLite 在发布后删除，持久权威产物为归档 CSV+manifest；审计已以持久归档+消费入口核验一致，无数据缺口。
2. **SMH `--start 660` 完整目录覆盖未证实**（S8-B 遗留，可能漏 id<660 事件）：属已知/未处理事项，非本次新增；不影响已入 12 条事件的正确性。
3. **12-31 两场 SMH 新年音乐会在窗为 OUTSIDE_WINDOW**（>12-22）：设计行为，非缺陷。
4. 未新增查询接口/未改代码：使用既有 `read_m4_s3_current.py` 完成查询验证（任务允许的入口），满足 S10-3 要求。

---

## 7. 最终结论

**PASS**

- **发布一致性**：指针→`20261122-200653-154955`，delivery_id 一致，7 输入与归档一一对应。
- **数据一致性**：INCLUDED=16（北京 3 / 深圳 11 / 上海 2），无重复，历史交付保留。
- **推荐查询**：两场 SMH（11-27、12-19）经现有入口可正常查询，字段/日期/城市/场馆/票价/资格正确且 INCLUDED；北京/深圳原有推荐无丢失、无异常新增。
- 全程只读，未修复/未改任何文件。

审计完成，已停止。未启动任何后续阶段；等待 ChatGPT 独立审阅本报告。
