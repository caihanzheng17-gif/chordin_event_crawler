# BJ-SH-S6-1-C — 发布后独立只读审计

- 日期：2026-11-22
- 性质：**独立只读审计**。未访问网络、未重新采集/重建/发布、未修改任何文件、未补数据/修复/清理、未扩大到上海来源/跨源去重/推荐算法审查。
- 审计对象：delivery_id=`20261122-174659-609617`，根 `m4_s5_s1_root_sIVxcE`。
- 方法：**直接读取实际文件**（manifest/CSV/inputs 拷贝/指针/历史交付/源数据），不依赖 S6-1-B 执行报告的汇总数字；凡「实际读取验证」与「引用 S6-1-B 所述」均显式区分。
- 结论：**PASS**

---

## 1. 实际检查的文件与路径

| 路径 | 状态 |
|---|---|
| `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261122-174659-609617/` | 存在 ✓ |
| `…/m4_s3_manifest.json`（1916B） | 存在 ✓ |
| `…/m4_s3_recommendations.csv`（46114B） | 存在 ✓ |
| `…/inputs/`（6 个 NDJSON 拷贝） | 存在 ✓ |
| `m4_s5_s1_root_sIVxcE/M4_S3_CURRENT/current_run.json` | 存在 ✓ |
| `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261117-203108-778093/`（历史） | 存在 ✓ |
| 源数据（5 输入 NDJSON、BMH NDJSON、BMH SQLite） | 未改 ✓ |

---

## 2. manifest / CSV / 输入清单 / 指针核验

### 2.1 manifest（实际读取）
- `rebuild=PASS`；`run_id_conflicts={}`；`cross_source_fid_groups=0`；`local_today=2026-11-22`。
- `inputs` 6 条：`szyyt×2`、`szso`、`meet-in-shanghai`、`szbo`、**`北京音乐厅`**，evidence 全 `REAL_RUNTIME` —— **与授权清单完全一致**。
- `counts`：runs_rebuilt=6、observations=417、events_projected=389、recommendable_rows=35。
- `status_counts`：OUTSIDE_WINDOW=21、INCLUDED=14；`on_sale_subset_count=5`；`warnings=[]`。

### 2.2 6 个输入副本 run_id（实际读取每条 run_header）
读全部 6 个拷贝的 run_header：
`e52edf…`(szyyt)、`fee84d…`(szyyt)、`d8e546…`(szso)、`89e0a5…`(meet-in-shanghai)、`6a33e1…`(szbo)、`f88936…`(北京音乐厅)。
- **6 个 run_id 唯一** ✓；来源逐条与授权一致 ✓。

### 2.3 指针（实际读取 `current_run.json`）
- `delivery_id=20261122-174659-609617` ✓
- `local_today=2026-11-22`、`generated_at=2026-11-22T17:46:59+08:00`、`window_days=30`
- `csv_path` / `manifest_path`（相对根）均解析到存在文件 → **指针日期与本次发布一致、指向正确新交付** ✓

---

## 3. 北京 / 上海 / 深圳逐城市实际数量（直接读 CSV）

CSV 总行数 **35**；`INCLUDED=14`、`OUTSIDE_WINDOW=21`；`INCLUDED by city = {深圳:11, 北京:3}`；city=上海 **0 行**（全表无上海）。

### 3.1 北京 = 3（实际读取）
| event_date | event_time | 名称 | scope/status | ticket_price |
|---|---|---|---|---|
| 2026-11-22 | 19:30 | 打开音乐之门——“无声之声”张楚晗音画钢琴独奏会 | CLASSICAL/VERIFIED | ¥99–399 |
| 2026-11-28 | 19:30 | 打开音乐之门·“弦音漫游”马魏家小提琴音乐会 | CLASSICAL/VERIFIED | ¥99–499 |
| 2026-12-19 | 19:30 | 乐见古典·盛原演绎勃拉姆斯晚期钢琴作品独奏音乐会 | CLASSICAL/VERIFIED | ¥99–499 |

### 3.2 上海 = 0（实际读取）
全表 city=上海 0 行；INCLUDED 中无上海。 ✓

### 3.3 深圳 = 11（实际读取）
| event_date | 名称 | scope/status |
|---|---|---|
| 11-22 15:00 | “未来音乐家”此刻·探戈与爱（szso） | CLASSICAL/VERIFIED |
| 11-22 19:30 | 《魔笛》音乐会版歌剧（szbo） | CLASSICAL/VERIFIED |
| 11-27 20:00 | 海之交响（szso） | CLASSICAL/VERIFIED |
| 11-27 20:00 | 深圳交响乐团2026-2027乐季——海之交响（szyyt） | CLASSICAL/VERIFIED |
| 11-29 15:00 | 无声之声——张楚晗音画钢琴独奏音乐会（szbo） | CLASSICAL/VERIFIED |
| 11-29 15:30 | 从莫扎特到拉赫玛尼诺夫——广州交响乐团音乐会（szyyt） | CLASSICAL/VERIFIED |
| 12-05 15:00 | “喜乐会”十九周年钜献 纪念莫扎特诞辰270周年…（szyyt） | CLASSICAL/VERIFIED |
| 12-11 20:00 | 布鲁克纳的浪漫（szso） | CLASSICAL/VERIFIED |
| 12-11 20:00 | 深圳交响乐团2026-2027乐季——布鲁克纳的…（szyyt） | CLASSICAL/VERIFIED |
| 12-12 20:00 | 翩跹琴舞——扬·利谢茨基钢琴独奏音乐会（szyyt） | CLASSICAL/VERIFIED |
| **12-18 20:00** | **深圳交响乐团2026-2027乐季——醇享勃兰登堡（szyyt）〔新增〕** | CLASSICAL/VERIFIED |

- 原有 10 条全部保留；**新增 1 条 12-18 醇享勃兰登堡**（原 OUTSIDE_WINDOW，因窗口上界 12-17→12-22 进入 INCLUDED）。

---

## 4. 14 条推荐记录核验（逐字段）

INCLUDED 全部 14 条（3 北京 + 11 深圳）逐一检查：
- 城市/演出日期/演出时间/场馆/演出名称/音乐范围/数据状态/票价/推荐状态字段**齐备且合理**；
- 每条 `is_recommendable=1`、`music_scope=CLASSICAL`、`data_status=VERIFIED`、`recommendation_status=INCLUDED`（异常扫描 0 命中）；
- **无重复记录**：全表 35 行 event_id 全唯一，`(source,event_id)` 对无重复；
- 票价与来源一致（北京 ¥99–399/499；深圳 szbo/szyyt 明文价；szso 无票价 → 空，符合源实况，非异常）。

---

## 5. 历史交付保留情况（实际读取）

`M4_S3_RUNS/` 现有两条：`20261117-203108-778093` + `20261122-174659-609617`。
- 历史 `20261117-203108-778093/` 的 `inputs/ manifest.csv` 完整，其 manifest `rebuild=PASS`、`local_today=2026-11-17`、inputs=5 —— **历史交付未受影响、完整保留** ✓

---

## 6. 源数据保护情况（实际读取）

审计过程中未写入/修改任何源文件。源数据快照（5 输入 NDJSON、BMH NDJSON、BMH SQLite `beijing_music_hall.sqlite`）大小与发布时一致（367575/10256/42636/37697/45466/6398/65536），未变更；本次审计仅读取。

---

## 7. 实际读取 vs 引用 S6-1-B 的区分

- **实际读取验证**：交付目录/manifest/6 输入 run_id/CSV 全部 35 行（含 14 INCLUDED 逐字段）/指针/历史交付/源数据 —— 见 §2–§6。
- **仅引用 S6-1-B 报告**（未在本审计重复验证的）：执行动作本身（`publish()` 接缝调用细节、单进程串行）、`today=2026-11-22` 作为入参。本审计以最终产物为准，反向印证其结果成立。

---

## 8. 发现的异常与未能验证事项

- **无阻断性异常**。
- 非实质观察（与参考文字的命名出入，不影响数据正确性）：新增深圳 12-18 事件的**实际名称**为「深圳交响乐团2026-2027乐季——醇享**勃兰登堡**」；S6-0/S6-1-A 预检文字中曾以截断「醇享勃拉姆斯」指代。实际 CSV 名称为 `醇享勃兰登堡`，CLASSICAL/VERIFIED/INCLUDED 均正确——属此前报告文案的不精确简称，本轮以实际数据为准。
- 未能验证项：发布期间进程的中间日志（非持久产物）；`publish()` 的 `run()` 临时目录已按设计清理，无法事后复核（该临时目录非交付产物，不构成缺口）。

---

## 9. 最终结论

**PASS**

- 新交付 `20261122-174659-609617` 完整：manifest/CSV/6 输入一致，6 run_id 唯一，来源与授权一致。
- 推荐结果（直接读 CSV）：**总 INCLUDED=14**；**北京 3**（张楚晗 11-22、马魏家 11-28、盛原 12-19）；**上海 0**；**深圳 11**（原 10 全保留 + 新增 12-18 醇享勃兰登堡）；无重复、无明显字段异常。
- 指针正确指向新交付且日期一致；历史 11-17 交付完整保留；源 NDJSON/SQLite 未被修改。
- 本任务仅为只读审计，不授权任何修改或下一次发布；未进行任何写入。
