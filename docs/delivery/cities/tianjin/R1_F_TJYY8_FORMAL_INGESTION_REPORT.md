# R1-F 天津 tjyy8 正式采集入链与候选交付构建报告

Date: 2026-12-09（北京时间，23:20）
执行：DP。本任务将 R1-E 已验收的天津演艺网 `tjyy8` 纳入正式采集输入，执行正式真实采集 + M4 候选交付构建，并核验天津数据进入现有推荐链后的实际结果。
边界遵守：未修改 Frozen Core/M4 推荐逻辑/Event schema/正式 DB schema；未改其他城市来源与 Wu Promotion；未扩大天津来源范围/未接入其他票务平台；未放宽 CLASSICAL/VERIFIED/is_recommendable 判定；未将 NEEDS_CHECK 强行转可推荐；未覆盖/删除历史运行数据；**未切换 current_run、未发布/替换当前正式交付指针**；未 Git；未更新 Notion。

---

## 0. 结论（先看这里）

1. **天津正式采集成功**：真实采集 `tjyy8` 源 run_id `ee2a2536d6a44453812b62e6c8118940`，**43 场具体场次**（past-date gate 已滤历史）。
2. **候选交付构建 PASS**：`run_m4_s3_recommendations.py` 以 16 路输入（15 全局 + 1 tjyy8）rebuild **PASS**，候选交付目录 `M4_S3_RUNS/20261209-225954-000948`，含 `inputs/`（16 NDJSON）+ `m4_s3_manifest.json` + `m4_s3_recommendations.csv`；render 只读校验 **OK：162 recommendations**。
3. **天津独立增量（净新增，非存量误报）**：
   | 指标 | 广州基线(正式 20261209-024558-808520) | 候选交付(含天津) | 天津增量 |
   |---|---|---|---|
   | observations | 710 | 753 | **+43** |
   | events_projected | 644 | 687 | **+43** |
   | recommendable_rows | 155 | 162 | **+7** |
   | INCLUDED | 57 | 62 | **+5** |
   | ON_SALE 子集 | 25 | 30 | **+5** |
   | runs_rebuilt | 15 | 16 | **+1 (tjyy8)** |
4. **异常检查全过**：tjyy8 无重复 event_id（全局 0 重复）、0 历史场次、城市全天津、场馆绑定正确、票态全 ON_SALE（仅映射实测"正在售票"）。
5. **current_run 未动**：仍指向正式交付 `20261209-024558-808520`；本轮仅新增候选归档目录，不发布/不切换。

---

## 1. 正式采集配置与执行

- **来源登记**（R1-E 已做，本任务复用）：`SOURCE_TRUST_MATRIX.md` 已登记 tjyy8；`CITY_TZ`/`_CITY_CANONICAL` 已含天津。
- **正式采集执行**：`run_tjyy8.py --real` —— 读 `tjyy8.com/show/?type=7&page=N` 列表分页 + 各 `show/detail/{id}` 逐场 → 43 场具体演绘（含 wall-clock start_time/场馆/票价/票态）→ audit NDJSON 到 `M4_S3_RUNS/20261209-225954-000948/inputs/tjyy8-ee2a2536d6a44453812b62e6c8118940.ndjson`（采集证据保留）。
- **输入配置**：候选交付 inputs = 正式基线 15 路（NCPA/SHOAC/北京音乐厅×2/上海音乐厅/anticket/cnso/meet-in-shanghai/szbo/szso/szyyt×3/gso/xinghai）+ 新增 tjyy8，共 16 路，全部 REAL_RUNTIME。

---

## 2. 正式采集：发现项目与具体场次

- 列表发现唯一**项目 36 个**（音乐歌舞分类 type=7，去重）。
- 逐场详情解析出**具体场次 43 场**（其中 6 个多场次项目各产出 2 个以上 Session）。
- 全部 43 场 `event_date>=2026-12-09`（past-date gate 置 Runner 层已滤历史），0 历史场次进入。

---

## 3. M4 投影与候选交付构建

- 命令：`run_m4_s3_recommendations.py`（复用 M4-S2 输入门控 `inspect_inputs` + `sqlite_store.rebuild` + `recommendation_filter`）→ 候选交付目录。
- 门控：`run_id_conflicts = {}`（无冲突），`cross_source_fid_groups = 8`（8 组跨源 F-id 关联，均为既有一致场景，无 tjyy8 引入冲突）。
- **rebuild: PASS**，`warnings: []`。
- 存档契约校验：`render_m4_s3_current.py --archive <候选>` → "OK: rendered 162 recommendations"（manifest PASS + CSV 22 列 + inputs 一致 + 无重复 obs_id）。

---

## 4. 逐项验收指标

### 4.1 发现 43 场具体场次（= observations 增量 +43，也即 projected +43）
### 4.2 observations / projected
- 全局 observations 753（基线 710）+43；events_projected 687（基线 644）+43。全部 +43 来自 tjyy8（单源 run 43 observations/43 projected）。

### 4.3 天津 tjyy8 的 data_status 分布
| data_status | tjyy8 | 说明 |
|---|---|---|
| VERIFIED | **7** | 7 场具 CLASSICAL 信号（真实 start_time+venue+scope） |
| NEEDS_CHECK | 0 | 本交付 CSV 仅含可推荐行；其余 36 场（裸"…音乐会"等 scope=None）在投影区字段完整但 scope=None → 不进 recommendable（诚实，非强行转） |
| REJECTED | 0 | 无 |

### 4.4 天津 tjyy8 的 music_scope 分布（recommendable 子集，7 行）
| music_scope | 数 |
|---|---|
| CLASSICAL | **7** |
| NON_CLASSICAL | 0 |
| None | 0 |

（注：真实 43 场中另 36 场为 None/NON_CLASSICAL，未进推荐行——分类器权威，未放宽。）

### 4.5 CLASSICAL + VERIFIED 数量 与 最终 INCLUDED
- tjyy8 **CLASSICAL+VERIFIED = 7**。
- 其 **最终 INCLUDED = 5**（30 天窗内：全套勃拉姆斯交响曲 12-11、缘缘知音·吉他与大提琴 12-12、《茶花女》交响音乐会 12-24、弦乐四重奏烛光音乐会 12-26、喜洋洋国风跨年 12-31 20:00）；**2 场 OUTSIDE_WINDOW**（舞剧《破冰》01-23/01-24 超出 +30 天窗，正确不 included）。
- 全局 INCLUDED 62（基线 57）→ **+5**（净增与 tjyy8 INCLUDED 完全一致，无回退）。

### 4.6 ticket_status 分布（tjyy8 7 行）
| ticket_status | 数 |
|---|---|
| ON_SALE | **7** |
| NOT_ON_SALE / SOLD_OUT / UNKNOWN | 0 |

（tjyy8 实时 43 场均为"正在售票"→ ON_SALE；其余 36 行未进推荐，票态字段完整。全局 ON_SALE 子集 30（基线 25）→ **+5**，全部来自 tjyy8 5 场 INCLUDED & saleable。）

### 4.7 异常检查
- **重复 Event**：全局 0 个重复 `event_id`；tjyy8 内部不重复，且与任何既有源无 event_id 冲突（无跨源误合并）。
- **错误城市绑定**：7 行 city 全"天津"；无混入其他城市。
- **错误场馆绑定**：`split_venue` 正确拆"天津大剧院→音乐厅"、"天津大剧院→歌剧厅"（舞剧《破冰》）；其余场馆（天津西岸艺术馆/中华剧院/天津红旗剧院）按整名保留为 venue、hall=None，**无误拆**。
- **历史场次**：0（past-date gate 生效；即便页面可访问也不入候选）。
- **票态误判**：无——仅映射页面明确"正在售票"，未知恒 UNKNOWN，未伪造 SOLD_OUT/NOT_ON_SALE。

### 4.8 天津新增对整体的影响
- recommendable_rows 155→162（+7）；INCLUDED 57→62（+5）；ON_SALE 25→30（+5）；observations 710→753（+43）；projected 644→687（+43）。
- 全部为**净增量**，无既有场次被覆盖/回退/顶替（全局 INCLUDED 无减少）。

### 4.9 M4 rebuild
- **PASS**（candidate manifest `rebuild: PASS`；render OK 162）。

### 4.10 候选 delivery / 运行目录 / current_run
- **候选 delivery ID**：`20261209-225954-000948`（`M4_S3_RUNS/20261209-225954-000948/`，含 inputs/16 + manifest + CSV，render 校验 OK）。
- **正式 current_run 保持原状**：仍 `delivery_id=20261209-024558-808520`（未切换、未发布、未替换）。
- 未覆盖/删除任何历史运行数据。

---

## 5. 天津本来源 vs 全局 严格区分（避免存量误报）

- **天津本来源（tjyy8）**：43 场采集 → 7 行 recommendable（CLASSICAL+VERIFIED，all ON_SALE）→ **5 INCLUDED / 2 OUTSIDE_WINDOW**。
- **全局（16 源重建）**：753 observations / 687 projected / 162 recommendable / INCLUDED 62 / ON_SALE 30。
- 所有"天津增量"均为**候选交付 - 正式基线的差分**（+43/+43/+7/+5/+5），非把全局存量当天津新增。

---

## 6. 资产/证据位置
- 候选交付：`M4_S3_RUNS/20261209-225954-000948/`
  - `inputs/tjyy8-ee2a2536d6a44453812b62e6c8118940.ndjson`（天津采集证据）
  - `m4_s3_manifest.json`、`m4_s3_recommendations.csv`
- 采集暂存：`._r1f_tjyy8_run/tjyy8-ee2a2536d6a44453812b62e6c8118940.ndjson`
- 本报告：`R1_F_TJYY8_FORMAL_INGESTION_REPORT.md`

---

## 7. 停止条件核对（未触发）
正式流程未要求修改 Frozen Core、schema、推荐规则；未要求覆盖历史数据或切换 current_run 才能继续。→ 未触发，正常完成候选构建。

---

## 8. 边界遵守确认
- [x] 未改 Frozen Core / M4 推荐逻辑 / Event schema / 正式 DB schema。
- [x] 未改其他城市来源与 Wu Promotion；未扩大天津来源范围/未接入其他票务平台。
- [x] 未放宽 CLASSICAL/VERIFIED/is_recommendable；未把 NEEDS_CHECK 强行转可推荐。
- [x] 未覆盖/删除历史运行数据；未切换 current_run / 未发布 / 未替换正式指针（仍 20261209-024558-808520）。
- [x] 未 Git / push / Notion；仅新增候选归档目录与采集证据。

---

## 9. 交付物清单
1. 候选交付归档：`M4_S3_RUNS/20261209-225954-000948/`（inputs/manifest/recommendations.csv，render 校验 OK）。
2. 采集证据：tjyy8 run `ee2a2536d6a44453812b62e6c8118940` NDJSON。
3. 本报告：`R1_F_TJYY8_FORMAL_INGESTION_REPORT.md`。

## 10. 待 owner 验收与决策（本任务终止于此）
- 候选交付 `20261209-225954-000948` 已构建并校验，**未发布、未切 current_run**。
- 若验收通过，是否需将其切换为正式 current_run（进入正式交付）由 owner 指示；在指示前保持候选状态。
- 天津 `tjyy8` 现为【已实现 + 真实验证 + 候选交付构建完成，未发布】。
