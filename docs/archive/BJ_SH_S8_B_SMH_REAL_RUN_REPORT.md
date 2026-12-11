# BJ-SH-S8-B — 上海音乐厅（SMH）单次真实运行报告

- 日期：2026-11-22
- 授权：按 S8-A 预检唯一建议命令，执行**单次**真实采集（非正式发布/非长期调度/非后续来源接入）。
- 结果：**真实采集成功；获得真实可推荐事件（4）；覆盖完整性部分未证实。**
- 交付报告：`BJ_SH_S8_B_SMH_REAL_RUN_REPORT.md`（本报告）。

---

## 1. 实际执行命令（与 S8-A §5 完全一致，未添加 `--offline`）

```
PYTHONUTF8=1 python3 scripts/run_shanghai_music_hall.py \
  --audit-dir .smh_real_run_20261122/audit \
  --out .smh_real_run_20261122/shanghai_music_hall.sqlite \
  --today 2026-11-22 \
  --start 660 --empty-limit 10
```

- **执行前确认**：`.smh_real_run_20261122/`、`audit/`、目标 SQLite 均**不存在**（无覆盖）；`--today=2026-11-22`；参数与 S8-A 一致；未触碰其他来源目录/数据库/发布交付。
- **运行输出**：`offline: False`（真实模式）→ `id_walk` 真实 `fetch_detail`；RUN_ID=`ca042fbce7bd45889e2bd77a10afd00e`；`EVENTS_RECORDED=12`；`REBUILD_STATUS=OK`（runs=1, observations=12, events=12）；**exit=0**。
- 只执行一次，未重试；仅写入指定隔离目录；未改任何源码/测试/配置；未改 Frozen Core/Event Schema/分类/去重/推荐；未重建主链、未发布指针；未清理产物。

---

## 2. 实际访问的 ID 范围 / 成功解析 / 停止位置

- 命令 `--start 660` → `id_walk` 从 id 660 向上逐 id 探测；连续 10 个解析失败（`empty_limit=10`）即停。
- 产物保留 **12 个事件**（源自剖析成功的若干 id）。
- ⚠️ **未能从产物枚举确切访问的 ID 集与第 10 个连续空 id 的确切位置**——adapter 的 `id_walk` 不向 NDJSON/SQLite 持久化逐 id 访问日志（仅持久化构建出的事件行），故只能从参数推断（start=660、empty_limit=10）。这不影响已得数据正确性，但属「未能验证」项（详见 §8）。
- 成功解析数量：12 个事件（对应若干个成功解析的项目，含多场次项目）。

---

## 3. audit replay 与 SQLite 完整性

- **replay**：`status=complete`，**corrupted_lines=0**，event_rows=12，meta.source=`上海音乐厅`。run_header STARTED，run_meta `outcome=ok_with_output`、`events_emitted=12`、`page_errors=0`。
- **SQLite**：`crawl_runs` 1 行（`上海音乐厅 / ok_with_output / events_emitted=12 / complete`）；`observations=12`；`events=12`；**`PRAGMA integrity_check = ok`**；events 与 observations 的 event_id 集合一致。
- （NDJSON 文件名前缀 `_____-` 为 `_safe_prefix` 把中文 source 净化成下划线所致，**不影响数据**；行内 `source=上海音乐厅` 正确。）

---

## 4. 字段分布（实际读取 SQLite）

| 维度 | 分布（observations） |
|---|---|
| data_status | **VERIFIED=10**，NEEDS_CHECK=2 |
| music_scope | CLASSICAL=4，MIXED=3，NON_CLASSICAL=3，None=2 |
| ticket_status | **ON_SALE=12**（全部） |
| is_recommendable | **1 × 4**，0 × 8 |

- 实例字段：全部 12 事件 city=上海、venue=上海音乐厅、venue_hall 独立（大厅/音乐立方-B2）、具体 date+time、真实票价区间、ON_SALE。program 来自 detail 散文（无结构化 performers）。

---

## 5. recommendable 数量与事件清单

**recommendable = 4**（全部 `data_status=VERIFIED AND music_scope=CLASSICAL`），列表：

| 日期 | 时间 | 名称 | 场馆/厅 | 票价 | 售票 |
|---|---|---|---|---|---|
| 2026-11-27 | 19:30 | 四季：维瓦尔第 × 皮亚佐拉——西班牙皇家歌剧院独奏家乐团与莱蒂西亚·莫雷诺音乐会 | 上海音乐厅/大厅 | ¥80-580 | ON_SALE |
| 2026-12-19 | 19:30 | 大师之夜・浪漫主义的美与激情 叶甫根尼・米哈伊洛夫钢琴独奏新年音乐会 | 上海音乐厅/大厅 | ¥100-480 | ON_SALE |
| 2026-12-31 | 19:00 | 闪耀2027——上海音乐厅新年音乐会：维也纳约翰施特劳斯管弦乐团® | 上海音乐厅/大厅 | ¥180-1080 | ON_SALE |
| 2026-12-31 | 22:30 | 闪耀2027——上海音乐厅新年音乐会：维也纳约翰施特劳斯管弦乐团®（次场） | 上海音乐厅/大厅 | ¥180-1080 | ON_SALE |

（后两条为同一项目的两个多场次 session，已正确拆分为独立事件。）

---

## 6. 窗口 `[2026-11-22, 2026-12-22]` 内可进入推荐的事件数

用冻结 `recommendation_filter.classify(row, today=2026-11-22)` 对 4 条 recommendable 实测：
- **2026-11-27** → **INCLUDED**（在窗）
- **2026-12-19** → **INCLUDED**（在窗）
- 2026-12-31 19:00 → **OUTSIDE_WINDOW**（>12-22）
- 2026-12-31 22:30 → **OUTSIDE_WINDOW**

**窗口内 INCLUDED = 2**（11-27 维瓦尔第×皮亚佐拉、12-19 大师之夜）。城市=上海∈CITY_TZ，不会被城市拒；两场 12-31 新年音乐会虽在采集产物中，但下游过滤会作为 OUTSIDE_WINDOW 排除（采集层保留、过滤层排除，属设计行为）。

（其余 8 条非 recommendable：2 条 NEEDS_CHECK〔None scope：交响音画《红楼梦·回响》、玲珑国乐·筝韵流芳〕、3 条 MIXED、3 条 NON_CLASSICAL。）

---

## 7. 真实采集 / 可推荐 / 覆盖三者的判定

| 判定项 | 结论 |
|---|---|
| **真实采集是否成功** | ✅ **是**——真实 HTTP 模式（offline=False），exit 0，replay complete、0 corrupted，SQLite integrity ok。 |
| **是否获得真实可推荐事件** | ✅ **是**——4 条 VERIFIED+CLASSICAL+ON_SALE 真实可推荐；窗口内 2 条可进入 INCLUDED。 |
| **是否覆盖完整** | ⚠️ **部分未证实**——`--start 660` 起始，可能遗漏低于 660 的事件；且产物未持久化逐 id 访问范围（详见 §8）。 |

---

## 8. 未能验证的完整性问题

1. **`--start 660` 可能遗漏较低 ID 的事件**：SMH 目录非连续尾部，`--start 660` 从该点向上遍历，**id<660 的事件未访问**，因此本次覆盖不构成「全目录」。S8-A 已将其列为明确的发现完整性折衷；本报告如实标记「覆盖完整未证实」。
2. **确切访问 ID 范围与第 10 个连续空 id 停止位置未持久化**：产物仅存事件行，无逐 id 访问日志（adapter 设计如此），故无法从产物回推确切遍历范围与停止点，只能从参数推断。属工具性记录缺口，非数据缺陷。
3. **发现完整性**（`DISCOVERY` 上报 UNKNOWN，Route A）：`id_walk` 停止原因无独立信号，harness 如实上报 UNKNOWN，未虚标 COMPLETE。
4. 本次为**单次来源验证**：仅证明「SMH 能真实采集出可推荐事件」，不代表已进入主推荐链/已发布（本次未重建主链、未发布指针）。

---

## 9. 最终结论

**PASS_WITH_CONCERNS**

- **PASS 依据**：以 S8-A 唯一建议命令完成**一次真实采集成功**（offline=False、exit 0、replay complete、0 corrupted、SQLite integrity ok）；产出 **12 条真实事件**，其中 **4 条 VERIFIED+CLASSICAL+ON_SALE 可推荐**，**窗口 `[2026-11-22, 2026-12-22]` 内 2 条（11-27、12-19）可进入 INCLUDED**；完整字段（date/time/venue/venue_hall/price/ticket）+ 真实票价 + ON_SALE。SMH 作为上海来源的真实推荐价值**实证成立**（区别于 LeYou 真实 0 可推荐）。
- **CONCERNS（非阻断单次验证目标）**：
  1. **`--start 660` 完整性未证实**（可能漏 id<660 事件；非全目录覆盖）；
  2. 逐 id 访问范围/停止点未持久化，无法从产物确证遍历范围；
  3. 两场 12-31 新年音乐会在窗为 OUTSIDE_WINDOW（设计行为，非本次问题）。

本次仅授权单次来源验证，未授权正式发布、长期调度或后续来源接入；未改任何数据/源码/配置/交付。
