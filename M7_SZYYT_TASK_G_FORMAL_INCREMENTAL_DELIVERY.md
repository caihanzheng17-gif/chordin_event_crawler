# M7_SZYYT_TASK_G_FORMAL_INCREMENTAL_DELIVERY

- **状态：FORMAL_DELIVERY_PUBLISHED**
- 执行者：DeepSeek（DP）；总控/最终验收：ChatGPT
- 日期：2026-12-04（Asia/Shanghai，以执行环境 live today=2026-12-04 为准）
- 授权：用户明确授权执行正式增量交付与指针切换/publish（本报告 §1）。

---

## 1. 用户授权与执行日期

- 用户消息 `M7_SZYYT_TASK_G_FORMAL_INCREMENTAL_DELIVERY`：显式授权执行正式增量交付，授权切换正式指针与 publish（"不需要再次询问是否允许切换指针或publish"），但保留"验收失败必须停在发布前"的约束。
- 执行日期：2026-12-04（live）。

## 2. 原正式基线与新 delivery_id

| | 原正式基线 | 新正式交付 |
|---|---|---|
| delivery_id | `20261201-201121-900717` | **`20261204-161151-474484`** |
| 输入条数 | 11 | **12** |
| 投影 events | 573 | 578 |
| recommendable | 99 | 102 |
| INCLUDED | 61 | 53 |
| OUTSIDE_WINDOW | 38 | 49 |
| on_sale_subset | 18 | 14 |
| cross_source_fid_groups | 7 | **7** |
| local_today | 2026-11-27 | **2026-12-04** |
| rebuild | PASS | **PASS** |

## 3. 12 条正式输入清单（含 run_id）

11 条历史基线输入 + 1 条新增 SZYYT Task G 批次（来源、evidence_level、路径逐条写入交付物 manifest 的 `inputs` 数组，与本报告一致）：

1. SHOAC / REAL_RUNTIME / `.m7_shoac_integrate_run_20261126_221719/inputs/SHOAC-d1aefda7f15d4d4bb3a4088bbf496f58.ndjson`
2. meet-in-shanghai / REAL_RUNTIME / `.m6_leyou_detail_formal_20261127/audit/meet-in-shanghai-841f4d269da24eac94ee8963071258a7.ndjson`
3. anticket / REAL_RUNTIME / `.m7_anticket_integrate_20261127/inputs/anticket-e5cde98b0c8640289a4c9ce79d211d6a.ndjson`
4. 上海音乐厅 / REAL_RUNTIME / `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261124-113544-948074/inputs/_____-ca042fbce7bd45889e2bd77a10afd00e.ndjson`
5. 北京音乐厅 / REAL_RUNTIME / `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261124-113544-948074/inputs/_____-f8893688e4b8419f8efed614cb75a6cb.ndjson`
6. NCPA / REAL_RUNTIME / `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261124-113544-948074/inputs/NCPA-4825e694b8d54bed827e82fc448a9230.ndjson`
7. szbo / REAL_RUNTIME / `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261124-113544-948074/inputs/szbo-6a33e1cb2c43423c8ba0888d10b24ceb.ndjson`
8. szso / REAL_RUNTIME / `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261124-113544-948074/inputs/szso-d8e546d89f7d4b60891698c2a156d9f8.ndjson`
9. szyyt / REAL_RUNTIME / `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261124-113544-948074/inputs/szyyt-e52edf8d377648918cbdf0a025abd492.ndjson`
10. szyyt / REAL_RUNTIME / `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261124-113544-948074/inputs/szyyt-fee84db60d22424abd18b174f69c69dd.ndjson`
11. cnso / REAL_RUNTIME / `._m7_cnso_schedule_runtime_verify/real-audit/cnso-7a21c6edb5c94f369fcdc28a058e3eee.ndjson`
12. **szyyt（新增 Task G）/ REAL_RUNTIME / `._m7_g_task_g/audit/szyyt-8aec2ec863a643808bb1ce77d58da895.ndjson`，run_id=`8aec2ec863a643808bb1ce77d58da895`（28 events，全 source=szyyt）**

## 4. live today

- **2026-12-04**（执行环境机器时钟，Asia/Shanghai）。
- 非隔离准备的 2026-11-27，亦非准备报告的 2026-12-03；本次以实际执行时 live today 重投影。

## 5. rebuild / projection / M4 read / publish 结果

- rebuild：**PASS**（12 runs，observations=638，events_projected=578，warnings=[]）。
- M4 投影：events_projected 573→**578**（+5，全为 SZYYT Task G；0 丢失）。
- M4 read（当前正式 read path）：current_run.json → 新 delivery，CSV/manifest/inputs 均可读，下游 79 项 read-current 测试通过。
- publish：**成功**，`PUBLISHED delivery_id=20261204-161151-474484`，指针原子更新。

## 6. 新旧投影数量对比

| 指标 | 基线(11输入) | 新(12输入) | 差异 | 归因 |
|---|---|---|---|---|
| observations | 610 | 638 | +28 | = Task G 28 事件 |
| events_projected | 573 | 578 | +5 | +5 全为 szyyt Task G（0 非szyyt新增，0 丢失）|
| recommendable | 99 | 102 | +3 | +3 全为 szyyt Task G |
| INCLUDED | 61 | 53 | −8 | 见 §7 迁移 |
| OUTSIDE_WINDOW | 38 | 49 | +11 | 见 §7 迁移 |
| on_sale_subset | 18 | 14 | −4 | 窗口前移致 4 条 on-sale 项离开窗内 |

（投影级保全经基线11输入单独重建 diff 实证：`baseline11 投影 IDs ⊂ staging12 投影 IDs`，lost=0；added=5 全 source=szyyt；added_other=0。）

## 7. INCLUDED / OUTSIDE_WINDOW 迁移明细（live today 2026-12-04）

仅窗移（2026-11-27→2026-12-04）+ Task G 新增，逐项可解释：

- **INCLUDED→OUTSIDE_WINDOW（17 项）**：事件日期在 2026-11-27..12-03（现居 today 之前）而致出窗。例：11-27 深圳爱乐"海之交响"(szyyt/szso)、11-28/29 国家大剧院歌剧《魔笛》、11-28/29 上海彩虹《星河旅馆》、11-28 海上雅乐、11-29 广州交响"从莫扎特到拉赫玛尼诺夫"、11-30 SHOAC 柴可夫斯基之夜、12-03 SHOAC 拉赫玛尼诺夫之夜、11-27 上海音乐厅"四季"、11-28 北京音乐厅"弦音漫游"等。
- **OUTSIDE_WINDOW→INCLUDED（7 项）**：事件日期在 2026-12-28..2027-01-03（新窗 [12-04,01-03] 末端，旧窗 [11-27,12-26] 之外）而新入窗。例：上海音乐厅"闪耀2027"×2(12-31)、szyyt 圣彼得堡爱乐新年(12-28)、meet-in-shanghai 安东尼亚诺(2027-01-01/12-31)、SHOAC"花样年华"(01-01)×2。
- **Task G 新增（3 项 recommendable）**：
  - `90b1c8f7` BBC威尔士新年音乐会 2027-01-01 → **INCLUDED**
  - `dc4ffcfd` 新西伯利亚爱乐新年音乐会 2026-12-30 → **INCLUDED**
  - `7edcdc11` 谭盾指挥·斯特拉文斯基 2027-01-22 → **OUTSIDE_WINDOW**
- 合计核对：INCLUDED=44(稳)+7(入)−17(出)+2(TaskG窗内)=**53** ✓；OUTSIDE=31(稳)+17(入)−7(出)+1(TaskG窗外)=**49** ✓。全部为时间窗迁移或 Task G 新增，无其他来源异常。

## 8. BBC Wales 票务 UNKNOWN 核对（关键）

交付物 CSV 中 BBC 场次 `90b1c8f7`（2027-01-01，"交通银行之夜 BBC威尔士国家交响乐团2027新年音乐会"）：

- ticket_status = **UNKNOWN**
- ticket_label = **票务未知**
- ticket_saleable = **False**
- data_status = VERIFIED；music_scope = CLASSICAL
- source_url = `https://www.szyyt.com/performance/show_100001108167168.html`（真实）
- **ticket_price 非空，但未被推断为 ON_SALE**（UNKNOWN 保持），符合要求。

## 9. F-id 与 cross_source_fid_groups 核对

- F-id：交付物 102 行 event_id **全唯一，0 冲突**（run_id_conflicts={}）。
- 同名多 event_id 组（《魔笛》6、《星河旅馆》2、"闪耀2027"2、"花样年华"2、瓦因施泰因3、拉赫林3 等）= 基线已存在、属**同源多场次身份**且均为独立 event_id，非 F-id 碰撞；经核对全部 `inBaseline=True`，**非 Task G 引入**。
- cross_source_fid_groups：基线 **7** = 新交付 **7**，不变；无自动合并。

## 10. 其他来源数据变化说明

- 投影级：0 个非 szyyt 事件新增、0 个历史投影事件丢失。
- 唯一变化=时间窗前移（today 11-27→12-04）导致的 INCLUDED/OUTSIDE 自然迁移（§7），无其他来源无解释变化。

## 11. 测试结果及既有无关失败区分

- **正式交付路径定向测试 53 项全过**：`test_m4_s4_s1_publish`、`test_m4_s3_recommendation_filter`、`test_v18_phase1_sqlite_rebuild`、`test_m4_s2_read_path` → PASS。
- **全量**：1721 passed / **3 failed** / 3 skipped。3 失败均为**已知既有无关失败**（本任务零生产代码改动，故不可能是本任务引入）：
  1. `test_m4_s4_s2_read_current::test_success_via_frozen_publisher`——知识库已记录的既有 `frozen_publisher` 失败；用 pytest 临时 `d1` fixture 断言 `on_sale_observed==1` 而未满足，**不读 live 指针**，与本交付无关。
  2. `test_prepare_shoac_publish::test_city_literal_mismatch_causes_needs_review`——日期敏感断言，随实时日期前移（today=2026-12-04）某事件由 INCLUDED 变 OUTSIDE_WINDOW，属时间型测试，与本交付无关。
  3. `test_source_provenance::test_ncpa_carries_verified_concert_hall_url`——NCPA source_url 经 M6 既有修复改用官方栏目 `/ycgp_220/` 而非 `/ycxm/`，测试断言未同步为已知旧断言失效，与本交付无关。
- **下游 read-current**：79 passed / 1 failed（同上既有 frozen_publisher）/ 2 skipped——新交付可被既有 read path 消费。

## 12. current_run.json 切换前后指向

- **切换前**：`20261201-201121-900717`（local_today=2026-11-27）。
- **切换后**：`20261204-161151-474484`（local_today=2026-12-04，generated_at=2026-12-04T16:11:51+08:00）。
- 切换采用 `publish_m4_s3_current.publish()` 的 `os.replace` 原子写，仅 PASS 后更新指针。

## 13. 正式 read path 验证

- current_run.json → 新 delivery 指向正确（csv_path/manifest_path/inputs_dir 均解析成功）。
- 新 CSV：102 行可读（含 BBC 与 3 条 Task G 新增，§8/§7 逐项核对）；manifest rebuild=PASS、cross_source_fid_groups=7；inputs/ 12 个 NDJSON。
- 既有 M4-S4-S2 read_current 读取新指针通过（79 passed），确认新 delivery 生效。

## 14. 归档路径

- 新正式交付（不可变归档）：`M4_S3_RUNS/20261204-161151-474484/`（m4_s3_recommendations.csv、m4_s3_manifest.json、inputs/ 12 ndjson）。
- 旧正式基线（保留，不清理）：`M4_S3_RUNS/20261201-201121-900717/` 及全部历史 delivery 均保留。
- 本任务工作目录：`._m7_szyyt_formal_incremental_delivery/`（staging 投影/校验驱动/自审脚本）。
- 交付报告：本文件 `M7_SZYYT_TASK_G_FORMAL_INCREMENTAL_DELIVERY.md`。

## 15. 执行者独立自审

- 输入完整：11 历史输入 + Task G（run_id 唯一）共 12 条，禁止替换遵循。
- 完整增量重建 PASS；live today=2026-12-04 重投影（未复制隔离准备投影）。
- 关键票态 BBC UNKNOWN/票务未知/False 且未由票价推断 ON_SALE ✓。
- 无未解释事件丢失 / 身份冲突（0 投影丢失、0 F-id 冲突、cross_source=7=7）。
- 指针成功切换 + publish 成功 + read path 验证通过。
- 旧 delivery 与全部历史归档保留，未清理。
- 零生产代码改动（仅新增任务工作目录内只读/交付驱动脚本）。
- 结束状态：**FORMAL_DELIVERY_PUBLISHED**。

---

*本报告区分实际执行结果与隔离准备预期，不将准备期数字写为正式结果。交付后交由 ChatGPT 总控最终验收。*
