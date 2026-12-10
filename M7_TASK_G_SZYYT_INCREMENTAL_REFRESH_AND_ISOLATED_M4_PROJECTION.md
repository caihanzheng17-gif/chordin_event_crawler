# M7_TASK_G_SZYYT_INCREMENTAL_REFRESH_AND_ISOLATED_M4_PROJECTION — SZYYT 单源增量刷新 + 隔离 M4 投影

- 日期：2026-12-03 22:02 起（Asia/Shanghai）
- 性质：单来源增量刷新 + 隔离 M4 验证（复用现有 Runtime/Adapter/M4 流程，零代码改动）
- 前置：Task F 确认 BBC 威尔士为 `FOUND_NOT_PROJECTED`（官网已上线、Adapter 无缺口、交付未含）
- 边界遵守：未改 Adapter / Frozen Core / identity / dedup / 推荐 / 跨源匹配；未改 Task C Tracker；未改 `current_run.json`；未写/未覆盖正式 M4 交付目录；未移动发布指针 / 未正式发布；未运行深圳其他来源或全量 Runtime；未为让 BBC 入 INCLUDED 改数据/放宽规则。

---

## 0. 结论速览

| 验收项 | 结果 |
|---|---|
| BBC 场次 Runtime 采集 | ✅ 成功（28 事件含 BBC） |
| M4 投影 | ✅ 成功（28 投影 / 21 recommendable） |
| recommendable | ✅ `is_recommendable=1` |
| INCLUDED | ✅ `recommendation_status=INCLUDED` |
| music_scope / data_status | ✅ CLASSICAL / VERIFIED |
| 票价 | ✅ 真实来源值 verbatim 保留 |
| 票务状态 | ✅ UNKNOWN（未因有价/审批推断 ON_SALE） |
| 新增场次 | ✅ 3（BBC/新西伯利亚/谭盾） |
| 隔离边界 | ✅ 正式交付/current_run 零改动 |

---

## 1. Runtime 入口、运行信息

- **入口**：`scripts/run_szyyt.py`（现有单源 Runtime，在线 `szyyt.crawl(today=...)` 真实抓取）
- **运行时间**：2026-12-03 22:02:41 +08:00
- **RUN_ID**：`8aec2ec863a643808bb1ce77d58da895`
- **采集数量/错误**：`EVENTS_RECORDED=28`；`REBUILD_STATUS=OK`（runs_rebuilt=1, files_skipped=0, observations=28, events_projected=28）；**0 页面错误**
- **原始输入**：`._m7_g_task_g/audit/szyyt-8aec2ec863a643808bb1ce77d58da895.ndjson`（28 事件，REAL 实测）
- **SQLite**：`._m7_g_task_g/szyyt.sqlite`（28 观察→28 投影）

隔离 M4 投影输入 = 该 NDJSON（`szyyt=REAL_RUNTIME`），输出 `._m7_g_task_g/m4_projection/`。

---

## 2. BBC 场次原始采集及投影证据

### 2.1 原始采集（NDJSON 事件）
- event_name「交通银行之夜 BBC威尔士国家交响乐团2027新年音乐会」
- event_date `2027-01-01` 20:00；city 深圳；venue 深圳音乐厅；venue_hall 二楼演奏大厅
- music_scope **CLASSICAL**；data_status **VERIFIED**
- ticket_status **UNKNOWN**；ticket_price `1680（VIP）、1480、1280、1080、880、680、480、280元`
- source_url `https://www.szyyt.com/performance/show_100001108167168.html`
- event_id `90b1c8f7e2d4a91a`

### 2.2 隔离投影（m4_s3_recommendations.csv 该行）
```
source=szyyt  evidence_level=REAL_RUNTIME  event_id=90b1c8f7e2d4a91a
event_date=2027-01-01  event_time=20:00  city=深圳  venue=深圳音乐厅  venue_hall=二楼演奏大厅
event_name=交通银行之夜 BBC威尔士国家交响乐团2027新年音乐会
music_scope=CLASSICAL  data_status=VERIFIED
ticket_status=UNKNOWN  ticket_label=票务未知  ticket_saleable=False
is_recommendable=1  recommendation_status=INCLUDED  review_reason=
source_url=...show_100001108167168.html  ticket_price=1680（VIP）、1480、1280、1080、880、680、480、280元
```

### 2.3 四项状态逐项区分（验收重点，不混为一谈）
| 状态 | BBC 场次 | 含义 |
|---|---|---|
| Runtime 采集成功 | ✅ 28 事件含 BBC | 官网当前推广卡已抓取 |
| M4 投影成功 | ✅ 28 投影 / 21 recommendable | SQLite rebuild 通过 |
| recommendable | ✅ =1 | 经 VERIFIED×CLASSICAL 等 read-path 判定 |
| INCLUDED | ✅ =INCLUDED | 2027-01-01 ∈ [2026-12-03, 2027-01-02] 30 天窗 |

票态证据核验：**ticket_status=UNKNOWN、ticket_saleable=False、ticket_label=票务未知**——即使源票价表存在、审批记录存在，**未推断 ON_SALE**（符合「无证据保持 UNKNOWN」要求）。

---

## 3. 新增其他场次汇总（本次快照较 Forming 交付的增量）

隔离投影 szyyt 集合 vs 正式交付 `20261201-201121-900717` szyyt 集合（show_id 比对，delivery 30 唯一卡，隔离 21 推荐卡）：

**NEW（本次新增、交付无）：3**
| show_id | 场次 | 日期 | 投影状态 | 备注 |
|---|---|---|---|---|
| 100001108167168 | **BBC威尔士国家交响乐团2027新年音乐会** | 2027-01-01 20:00 | **INCLUDED** | 目标场 |
| 100001110956763 | 俄罗斯新西伯利亚爱乐乐团2027新年音乐会 | 2026-12-30 19:30 | **INCLUDED** | 新增，窗内 |
| 100001105393844 | 深圳交响乐团·谭盾指挥·斯特拉文斯基与现代交响 | 2027-01-22 20:00 | OUTSIDE_WINDOW | 新增，窗外 |

**未出现在隔离投影（12，两类原因）**：
- 5 条仍在本页推广位但**非 recommendable**（scope NON_CLASSICAL/MIXED → 不进推荐 CSV）：维也纳圆舞曲(12-25)、漫游室内乐VII 摇滚施特劳斯(12-24)、万里长城·香港影视金曲交响(12-19)、席夫Ⅰ/Ⅱ(01-30/01-31)。**非丢失**。
- 7 条**已从官网推广位轮换下线**（不在本次 28 卡 crawl，多为已过/临近过去的旧卡：11-06 古琴/吕思清、11-07 管风琴、11-13 卡蒂雅、11-27 海之交响、11-29 广州交响、12-04 Simone、12-05 鼎奏）。**属官网推广位自然轮换，非数据删除**。
- 说明：SZYYT Adapter 的 Discovery 面 = 官网**当前推广卡**（~28 张，Task F/既有 S2 设计），非全目录抓取；单源隔离投影自然少于聚合 99 行的正式交付。

**变化**：无推荐规则/字段语义变化；szyyt 扩展场次仅因快照窗口不同。

---

## 4. 与正式交付的差异（szyyt 维度）

| 维度 | 正式交付 20261201 | 本次隔离单源 |
|---|---|---|
| szyyt 唯一 show | 30（两次输入去重） | 21 推荐卡（fresh 28 卡中） |
| BBC威尔士 100001108167168 | ❌ 无 | ✅ INCLUDED |
| 新西伯利亚 12-30 | ❌ 无 | ✅ INCLUDED |
| 谭盾 01-22 | ❌ 无 | ✅ OUTSIDE_WINDOW |
| 旧/轮换下线卡 | 有 | 无（本轮官网推广位已不含） |

差异成因 = ①本次新增 3 张首页推广卡（12-01 后上线）；②首页推广位轮换使旧卡出位。**均为 Discovery 面快照差异，非推荐逻辑或数据被删。**

---

## 5. 隔离运行与正式交付边界确认

- 全部产物写入 `._m7_g_task_g/`（audit NDJSON + SQLite + m4_projection——隔离目录），**未写 M4_S3_RUNS / M4_S3_CURRENT**。
- `M4_S3_CURRENT/current_run.json` mtime `2026-12-01 20:11`（未动）
- `M4_S3_RUNS/20261201-201121-900717/m4_s3_recommendations.csv` mtime `2026-12-01 20:11`（未动）
- 未移动发布指针；未执行 publish；未并入任何来源的正式输入批次。
- 未改任何 Adapter / pipeline / 测试文件。

---

## 6. 是否建议后续正式交付更新

- **建议（待总控）**：将本次 szyyt 刷新（含 BBC威尔士 / 新西伯利亚 12-30 / 谭盾 01-22 等新增卡）纳入一次正式 re-projection/交付，使 BBC威尔士（以及 12-30 新西伯利亚爱乐）由隔离 INCLUDED 进入正式候选。
- 由于 SZYYT Discovery 面=当前推广位（非全目录），若要完整覆盖跨交付的 szyyt 场次，宜保留历史输入批次合并投影（正式交付原用多 szyyt 输入去重），避免「轮换下线卡」在单快照下回溯丢失视图。
- **不自行发布**；本任务仅完成隔离验证并给出建议。

---

## 7. 工程边界遵守确认

- ✅ 未改 Adapter / Frozen Core / identity / dedup / 推荐 / 跨源匹配。
- ✅ 未改 Task C Tracker。
- ✅ 未改 current_run.json / M4 正式目录 / 发布指针；未正式发布。
- ✅ 仅运行 SZYYT 单源；未运行深圳其他源或全量 Runtime。
- ✅ 未为让 BBC 入 INCLUDED 而改数据/放宽规则（INCLUDED 由既有 30 天窗 + recommendable 自然得出）。
- ✅ 新增运行产物/隔离投影仅存于 `._m7_g_task_g/`，不影响正式交付。

---

**本任务完成即暂停；等待总控验收；未自行发布。**
