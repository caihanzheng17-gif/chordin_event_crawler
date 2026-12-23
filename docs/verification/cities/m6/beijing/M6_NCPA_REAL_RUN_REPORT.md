# M6-NCPA — 国家大剧院首次隔离真实运行报告

- 日期：2026-11-23
- 性质：**一次隔离真实网络采集**（`scripts/run_ncpa_real.py`，已完成离线验证，离线套件 10 passed）。未修改任何代码/配置/测试/fixtures；未修改 Frozen Core、Event Schema、推荐逻辑、Renderer、`current_run.json`；未发布；未清理/覆盖既有运行目录。按授权仅运行一次、不重试、不调用详情页/wticket 接口。
- **验收结论：PASS_WITH_CONCERNS**。采集与存储链路完整（replay complete / corrupted=0 / integrity ok），并产出 **29 条 VERIFIED+CLASSICAL+recommendable 真实可推荐事件**；concerns 为源端固有限制（ticket_price/ticket_status/program 字段 NCPA calendar 不提供，按授权不调 wticket），非运行缺陷。

---

## 1. 运行参数与命令

```
PYTHONUTF8=1 python3 scripts/run_ncpa_real.py \
  --audit-dir .m6_ncpa_real_run_20261123_212322/audit \
  --out .m6_ncpa_real_run_20261123_212322/ncpa.sqlite \
  --today 2026-11-23 \
  --months 2026-11,2026-12
```

- 实时窗口（冻结 `run_ncpa_offline`）：2026-11-22 .. 2026-12-21（inclusive）
- `today=2026-11-23` ≤ 窗口终点，合法；请求月份 2026-11、2026-12 覆盖窗口。
- 输出路径运行前均不存在（全新隔离目录）。**exit 0**；`RUN_ID=4825e694b8d54bed827e82fc448a9230`。

---

## 2. 采集完整性

| 项 | 实测 | 结果 |
|---|---|---|
| 各月份请求 | 2026-11、2026-12 均真实 GET（`ncpa.fetch_calendar`，`urlopen` 到 www.chncpa.org，UA=Chordins-Event-Crawler/1.0，timeout=20） | OK |
| 窗内 NCPA actual-hall sessions | `COLLECT_NCPA_HALL_IN_WINDOW: 74` | — |
| events 记录 | `EVENTS_RECORDED: 70` | — |
| Audit replay | `crawl_runs.audit_status=complete`，`page_errors=0`，`outcome=ok_with_output` | ✅ complete |
| corrupted_lines | NDJSON 原始逐行解析 0 坏行；`crawl_runs.corrupted_lines=0` | ✅ 0 |
| SQLite integrity | `PRAGMA integrity_check → ok` | ✅ |
| crawl_runs / observations / events | **1 / 70 / 68** | — |
| 重建 | `REBUILD_STATUS=OK`；`runs_rebuilt=1, files_skipped=0, observations=70, events_projected=68` | ✅ |

**70 观测 → 68 事件 的说明**：`events` 表按 event_id 去重为最新（latest projection）。观测级有 2 个 event_id 各出现 2 次（阿列戈·瓦因施泰因钢琴独奏 2026-12-05 19:30、原创舞剧《锦鲤》2026-11-29 19:30），同一日期/同一时间/同一厅被 calendar 返回两次，去重后各保留 1 条；`(event_id,event_date,start_time)` 三元组不重复数 = 68 = events 表行数，**无会话丢失**。

---

## 3. 数据质量（events 投影 n=68；括号注 observations n=70 处）

| 维度 | 分布 | 结果 |
|---|---|---|
| data_status | VERIFIED **29** / NEEDS_CHECK **39** | — |
| music_scope | CLASSICAL **29** / None **39** | — |
| is_recommendable | 1 → **29** / 0 → 39 | ✅ 产出有效可推荐 |
| ticket_status | UNKNOWN **68/68**（100%） | 源端限制* |
| ticket_price | None **70/70**（100%） | 源端限制* |
| venue | 国家大剧院 68/68（全为 actual venue，无北京艺术中心/台湖泄漏） | ✅ |
| venue_hall | 音乐厅 22 / 小剧场 19 / 戏剧场 17 / 歌剧院 12（= 四大 actual hall） | ✅ |
| program | None **70/70**（无任何伪造曲目） | ✅ |
| source_url | 68 个 distinct，域均 `www.chncpa.org`，malformed 0（仅格式抽查，未发起详情页请求） | ✅ |
| 窗口 | event_date 范围 2026-11-23..2026-12-21，窗外 0 | ✅ |
| 重复 event_id（events） | **0** | ✅ |

*NCPA calendar JSON 不提供票务/曲目字段；按本次授权不调用 wticket，故 ticket_price/ticket_status 恒 None/UNKNOWN、program 恒 None —— 这是诚实结果（不伪造价格/状态/曲目），非运行缺陷。

**franchise 一致性**：`VERIFIED ∧ CLASSICAL ∧ rec=1` = 30（obs）/ **29（events 去重后）**；`NEEDS_CHECK ∧ None ∧ rec=0` = 40。30→29 的一减即上述瓦因施泰因 2 观测去重为 1 事件。

---

## 4. 重点检查

- **北京国家大剧院（实际 venue）产出**：68 事件全属国家大剧院四大厅，无 北京艺术中心 / 台湖 泄漏。音乐厅（国家大剧院音乐厅）**22 条**，其中 VERIFIED+CLASSICAL 可推荐含 中国交响乐团《贝九·九歌》交响合唱、皮奥特·安德谢夫斯基钢琴独奏、国家大剧院合唱团十七周年、俞峰×吕思清《双峰的协奏》等；NEEDS_CHECK 含“乐队的肖像”北京交响乐团、维也纳-柏林爱乐合奏团、中国电影乐团“拉丁之夜”等（源端无可判定乐种信息 → 诚实 NEEDS_CHECK）。
- **泛词标题 → program=None 保留**：70/70 均 program=None，未对任何“泛词/非古典”标题臆造曲目或乐种。✅
- **非古典排除**：记录数据中 **0 条** `红旗/歌舞团` 相关事件。红旗歌舞团类非古典演出未进入窗内 actual-hall 采集产出（或被窗口/venue 门槛排除，或该档期不在请求月份），诚实呈现。✅（注：按“只运行一次”约束未二次拉取 calendar 单项复核丢弃明细。）
- **重复 event_id**：events 投影 **0 重复**；观测级 2 处同日同时同厅返回两次分别正确去重，无数据丢失。✅

---

## 5. 验收结论

**PASS_WITH_CONCERNS**

- **PASS 依据**：采集→过滤→Event 构建→audit NDJSON→SQLite 全链路完整；audit replay complete、corrupted_lines=0、SQLite integrity ok、无重复 event_id；真实产出 **29 条 VERIFIED+CLASSICAL+recommendable（窗内）** 可推荐事件 —— 满足“链路完整且产生有效可推荐事件”。
- **CONCERNS（均为源端/授权固有限制，非本运行缺陷）**：
  1. `ticket_price` 0/70、`ticket_status` 100% UNKNOWN —— 本次授权不调 wticket，且 NCPA calendar 不供票务字段；
  2. `program` 100% None —— NCPA calendar 不供曲目字段；故 40/68 事件因 `music_scope=None` 落 NEEDS_CHECK（多为歌剧/话剧/舞剧/昆曲/晋剧/芭蕾等非纯古典或需曲目方判定的演出），如实未误标 CLASSICAL。

**边界声明**：本轮仅为一次隔离真实运行；未正式接入、未发布、未改变 Runtime 与 current pointer；已停止，等待独立审查。

---

## 6. 输出目录

```
.m6_ncpa_real_run_20261123_212322/
├── audit/NCPA-4825e694b8d54bed827e82fc448a9230.ndjson   (65,197 B, 70 event rows, complete)
└── ncpa.sqlite                                          (180,224 B, integrity ok)
```

- RUN_ID：`4825e694b8d54bed827e82fc448a9230`
- run_started_at / finished_at：2026-11-23T21:25:43+08:00 / 21:25:44+08:00
