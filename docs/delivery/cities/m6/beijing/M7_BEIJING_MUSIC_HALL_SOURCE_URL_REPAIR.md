# M7_BEIJING_MUSIC_HALL_SOURCE_URL_REPAIR — 北京音乐厅 source_url 修复

- 日期: 2026-12-04（`Asia/Shanghai`）
- 范围: 北京音乐厅（`北京音乐厅` source）source_url 缺失问题，只读 + 隔离复现/验证；不涉及 NCPA。
- 边界遵守: 未改 `current_run.json`；未改任何正式交付目录/归档；未运行 publish；未触碰 Frozen Core；
  未改其他来源；隔离运行结果**不**视为正式交付修复完成。
- 证据/产物: `._m7_bmh_url_repair/`（含 `detail_238930038.html` 实时详情页存证、`isolated_recapture.py` 隔离驱动、
  `isolated/` 隔离重采集 NDJSON + SQLite + 投影 CSV）。

---

## 0. 结论速览

- **根因**：不是代码缺陷，而是**过期的观察数据**。当前正式交付 `20261201-201121-900717` 复用了 **2026-11-22**
  采集的北京音乐厅观察记录（`run_started_at=2026-11-22T16:04:46`，`app_version=run_beijing_music_hall@bj-sh-s5-2`），
  该批记录的 `event_json.source_url` 与行级 `source_url` **均为空**。2026-12-01 交付未重新采集，直接沿用这些过期观察。
- **当前 Adapter 代码已正确**：2026-12-01 已加入 `detail_url()`，离线复现所有北京音乐厅事件均带非空真实 URL。
- **最小修复**：**零源码改动**（Adapter/管线已正确）；需的是**重新采集 + 隔离重投影**（已验证可行），
  正式重交付是已被 DP-2 标记的「adapter 已修未重交付」待办，本轮按要求**不发布**。
- **身份不受影响**：北京音乐厅事件全部为完整 F 分支（city/date/time/venue/name 齐备），`source_url` **不参与** F-id；
  实测空 URL vs 真实 URL 的 event_id **逐字节相同**（`f0593a0a0d22d76d` 等 3 条均一致）。
- **测试**：北京音乐厅 14 测试 + E2E 10 测试 + dedup/推荐过滤 31 测试全绿，零回归。

---

## 1. 问题复现证据

### 1.1 交付中的现象
当前正式交付 CSV（`M4_S3_RUNS/20261201-201121-900717/m4_s3_recommendations.csv`）中北京音乐厅 3 条 recommendable 行 `source_url` 全为空：

| event_id | 演出 | 日期 | recommendation_status | source_url | ticket_status | ticket_price |
|---|---|---|---|---|---|---|
| `f0593a0a0d22d76d` | 打开音乐之门——“无声之声”张楚晗音画钢琴独奏会 | 2026-11-22 | OUTSIDE_WINDOW | **空** | ON_SALE | ¥99–399 |
| `5afc121c5f5350fe` | 打开音乐之门·“弦音漫游”马魏家小提琴音乐会 | 2026-11-28 | INCLUDED | **空** | ON_SALE | ¥99–499 |
| `ff6f2b1227e49a94` | 乐见古典·盛原演绎勃拉姆斯晚期钢琴作品独奏音乐会 | 2026-12-19 | INCLUDED | **空** | ON_SALE | ¥99–499 |

> 事实更正：任务描述说「3 条 INCLUDED」，实为 **3 条 recommendable（is_recommendable=1）**，其中 2 条 INCLUDED（11-28、12-19）、1 条 OUTSIDE_WINDOW（11-22）。三者 source_url 均为空。

### 1.2 观察记录本身即为空（非投影丢字段）
这些行由 observation `f8893688e4b8419f8efed614cb75a6cb:{0,1,3}` 支撑。直接读 NDJSON 原始观察：

```
header.run_started_at = 2026-11-22T16:04:46+08:00
event_json.source_url = ''     (7/7 条北京音乐厅 event_json 全部为空)
外层行 source_url     = ''     (同样为空)
```

→ **source_url 在采集时即未被写入观察（Adapter 当时尚未赋值），不是 M4 读取/投影丢字段。**

### 1.3 当前 Adapter 离线复现：已产出真实 URL
用**当前** `sources/beijing_music_hall.py` 对同仓库真实 fixture `list_2026_10/11/all_page1.json` 调 `build_events`：

```
2026-10-01  url=https://www.bjconcerthall.cn/bjyyt/ycgp/ycgpxq.shtml?type=pc&projectId=238930038&eventId=277808569
2026-10-03  url=https://www.bjconcerthall.cn/bjyyt/ycgp/ycgpxq.shtml?type=pc&projectId=238814024&eventId=276779196
...（全部 13 事件均非空）
```

- `detail_url(projectId, eventId)` 仅由两个真实 Discovery 字段（project-level `projectId` + 逐场 `eventId`）构造，**非猜测**。
- 实时验证：`https://www.bjconcerthall.cn/bjyyt/ycgp/ycgpxq.shtml?type=pc&projectId=238930038&eventId=277808569` **HTTP 200**（43 KB，含 projectId/eventId，官方逐场 SSR 路由），非首页/搜索页。

---

## 2. URL 丢失的准确环节

**丢失环节 = 观察采集点（2026-11-22 的 Adapter 未赋值 source_url）**，而非 Adapter/映射/渲染。

沿数据链路逐节判定（均实证）：
| 环节 | 状态 |
|---|---|
| 原始页面（JSON API，project+eventId） | ✅ 存在具体逐场 id，前端有 canonical `ycgpxq.shtml?type=pc&projectId=&eventId=` 模板：已验证 HTTP 200 |
| Adapter 提取/规范化 URL | ✅ 当前 `detail_url()` 已提取并赋值到 `Event.source_url`（离线复现非空） |
| Event 构建（`build_events`） | ✅ `source_url` 写入 `Event.source_url` 并被 `make_event_id` 消费 |
| 观察落盘（NDJSON `event_json.source_url`） | ❌ **2026-11-22 采集批次此处为空**（旧 Adapter 构建，未赋值） |
| SQLite / projection / M4 读取 | ✅ 投影时把 `event_json.source_url` → CSV `source_url` 列（隔离投影实证：从 event_json 原样带到 CSV），拿到空的就投影为空 |
| 最终交付 CSV | 为空（因上游观察为空） |

结论：**不是字段映射问题，也不是来源页面结构/解析问题；是数据采集时间点问题** —— 需要以**已修复的 Adapter 重新采集**才能让观察携带 source_url。

---

## 3. 修改文件及最小改动说明

**源码改动：0 文件。** 本轮不修改任何 `sources/*.py`、`pipeline/*.py`、`scripts/*.py`、Frozen Core。

原因：北京音乐厅 source_url 的代码级修复已在 `M7_BEIJING_SOURCE_COMPLETION`（2026-12-01）完成并测试覆盖
（`detail_url()` + `build_events` 赋值 + 身份保持测试）。当前正式交付的空 URL 源于其复用的 2026-11-22 旧观察，
**不是当前代码**。因此最小修复 = 用现有正确 Adapter **重新采集**，再做隔离重投影验证，无需改码。

📌 本轮按安全边界**不更新正式交付**；重采集 → 重投影 → 正式重发布是 DP-2 已标记的「北京音乐厅 source_url 复跑交付」待办，
需要总控授权后再执行发布（当前只是隔离验证就绪）。

---

## 4. 隔离重采集 + 隔离重投影（只读验证，未发布）

新增 `._m7_bmh_url_repair/isolated_recapture.py`（隔离驱动，复用 frozen `audit_log` / `beijing_music_hall.build_events` /
`sqlite_store.rebuild` / `run_m4_s3_recommendations.run`），产物在 `._m7_bmh_url_repair/isolated/`：

1. **隔离重采集**：用当前 Adapter 对真实 fixture 重采集 → 新 NDJSON `_____-15b763...ndjson`，13 事件。
   - `event_json.source_url` 全非空的观察数 **0 / 13**（即全部非空）。
2. **隔离 rebuild**：`runs=1 obs=13 projected=10`（通过 frozen `sqlite_store.rebuild`）。
3. **隔离 M4 投影**：`run_m4_s3_recommendations.run()` 生成投影 CSV，北京音乐厅 6 条 recommendable 行 **全部 `source_url` 非空**（OK）。
4. **CSV↔NDJSON 一致**：投影 CSV 的 `source_url` 与对应 `event_json.source_url` 逐字符一致（如 `...projectId=238823022&eventId=276787210`）。

这证明：一旦以正确 Adapter 重新采集，frozen 投影链路会原样把 source_url 带到交付 CSV，无需改任何代码。

---

## 5. 新增测试与测试结果

本轮**未新增测试文件**：北京音乐厅 source_url 的代码测试已在 12-01 完成并含于 test 套件
（`test_detail_url_is_canonical_real_detail_page_template` / `test_build_events_source_url_is_real_not_guessed` /
`test_build_events_source_url_preserves_event_identity`）。本轮补充的是**隔离端到端证据**与**回归复核**。

针对任务 Phase 3 要求逐条给出证据：

| 任务要求 | 证据 |
|---|---|
| 正常具体场次保留真实 source_url | 离线复现 13 事件全非空真实 URL；隔离投影 6 行全 OK；实时 HTTP 200 |
| 缺少原始链接时保持缺失、不生成虚假 URL | Adapter 仅由真实 projectId+eventId 构造 URL；不改为非空；`test_build_events_source_url_is_real_not_guessed` 覆盖 |
| URL 不影响 F-id / P-id / 去重 | F 分支不含 source_url；空/真实 URL 两态 3 条 event_id 逐字节相同；`test_...preserves_event_identity` 覆盖 |
| 票价 / ON_SALE 等字段不回归 | 重采集 & 投影的 price=¥99–499 等与交付一致、ticket_status=ON_SALE 一致、data_status=VERIFIED 一致 |
| 相关/回归测试通过 | 见下方实测 |

回归测试实测（`PYTHONUTF8=1`）：
```
test_beijing_music_hall_adapter.py ................. 14 passed
test_phase2_beijing_music_hall_e2e.py ............... 10 passed
test_dedup.py + test_dedup_boundary.py
  + test_m4_s3_recommendation_filter.py ............. 31 passed
```

---

## 6. 修复前后字段对比（交付层面，预期）

以正式交付中 3 条北京音乐厅 recommendable 行为例（source_url：前 = 当前交付，后 = 以正确 Adapter 重采集+重投影预期）：

| event_id | 前 source_url | 后 source_url（重采集所得） | 其他字段 |
|---|---|---|---|
| `f0593a0a0d22d76d`（11-22） | 空 | `https://www.bjconcerthall.cn/bjyyt/ycgp/ycgpxq.shtml?type=pc&projectId=<pid>&eventId=<eid>` | 不变（price/ON_SALE/VERIFIED/CLASSICAL，OUTSIDE_WINDOW） |
| `5afc121c5f5350fe`（11-28） | 空 | 同上模板（真实逐场 pid/eid） | 不变（INCLUDED） |
| `ff6f2b1227e49a94`（12-19） | 空 | 同上模板（真实逐场 pid/eid） | 不变（INCLUDED） |

> 说明：具体 pid/eid 需对相关月份做真实重采集才能取得；隔离投影已验证「重采集后 CSV 必携带 source_url」的机制与身份稳定。
> F-id 在空/真实 URL 两态下逐字节相同（§2.3 / §5），故重投影后去重、推荐计数、同场分组均不受影响。

---

## 7. Frozen Core 与正式交付边界确认

- **Frozen Core**：未修改 `pipeline/`、`models/`、Event Schema、身份/去重/推荐逻辑。`detail_url` 早已存在于 Frozen Adapter。
- **正式交付**：未改 `M4_S3_RUNS/*`、`M4_S3_CURRENT/current_run.json`、`M4_S5_S2_rendered/`、历史归档。mtime 复核均早于本轮。
- **current_run.json**：未触碰（mtime 2026-12-01 20:11，早于本轮）。
- **其他来源**：未改任何来源数据。
- **隔离 vs 正式**：本轮所有产物均在 `._m7_bmh_url_repair/` 隔离目录，且报告明确标注「隔离结果 ≠ 正式修复完成」。
- **未运行 publish / 未运行正式 re-capture**：真实重采集+重新发布留待总控授权，按 DP-2 待办顺序执行。

---

## 8. 执行者独立自审结论

- 复现基于**真实数据链路**：直接读当前交付 CSV 与原始 NDJSON 观察，确认空 URL 是采集时未赋值，而非投影丢失。
- 当前 Adapter 正确性以**当前冻结代码离线复现**（13 事件全非空真实 URL）与**实时 HTTP 200** 双重验证，非仅代码推断。
- URL 真实性：由项目真实 `projectId` + 逐场 `eventId` 构造，页面 200 且含 id，非首页/搜索页填充。
- 身份稳定性：F 分支不含 source_url，实测两态 event_id 逐字节相同 → 不会改变去重/推荐/同场。
- 隔离端到端证明时钟链路 source_url 原样透传到 CSV；回归测试全绿。
- 明确标注：正式重采集+重新发布未执行（边界要求），DP-2「adapter 已修未重交付」待办保持，需总控授权后执行。
- 未发现需修改 Frozen Core 的阻塞，故直接给出零源码改动的复跑就绪结论，未触达「只能改 Frozen 才可修」的停止分支。

---

## 附：隔离产物清单
```
._m7_bmh_url_repair/
├── detail_238930038.html              # 实时逐场详情页存证（HTTP 200）
├── isolated_recapture.py              # 隔离重采集+重投影驱动（只读）
└── isolated/
    ├── _____-15b763e883a341ea9c54cf48e1806898.ndjson   # 隔离重采集（13 事件，source_url 全非空）
    ├── isolated.sqlite                                 # 隔离 rebuild
    └── projected/m4_s3_recommendations.csv             # 隔离投影（北京音乐厅 6 行 source_url 全 OK）
```
