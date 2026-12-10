# M7_GZDJY_ADAPTER_IMPLEMENTATION_REPORT — 广州大剧院 Adapter 正式开发（任务 A）

- 日期: 2026-12-02
- 状态: 实施完成 + 离线验证 PASS（**未发布正式交付**，candidate 阶段）
- 范围: `sources/gzdjy.py` + `scripts/run_gzdjy.py` + `tests/test_gzdjy_adapter.py` + `fixtures/gzdjy/`（真实响应）

## 1. 概览

将 `sources/gzdjy.py` 从 READY_FOR_IMPLEMENTATION 推进为可验证的 Adapter 实现。复用全部 Frozen 构建块
（`pipeline.build_event / pipeline.validate / pipeline.dedup.make_event_id /
pipeline.lifecycle.apply_lifecycle / pipeline.classify / pipeline.audit_log /
pipeline.sqlite_store`），**零 Frozen Core 改动**。广州已在 `CITY_TZ`(Asia/Shanghai)，无需 owner 变更。

## 2. 新增 / 改动文件

| 文件 | 类型 | 说明 |
|---|---|---|
| `sources/gzdjy.py` | 新增 Adapter | 发现(searchV5)+详情(八piao)+中文日期多场次 split+venue/hall split+分类+建 Event |
| `scripts/run_gzdjy.py` | 新增 Runtime | 三态终止，audit NDJSON → SQLite，默认离线(0 网络)，`--real` 实采 |
| `tests/test_gzdjy_adapter.py` | 新增测试 | 25 用例，全 fixture 驱动，零网络 |
| `fixtures/gzdjy/` | 新增 fixtures | searchV5_all.json(16 decoded rows)、searchV5_page1.raw、searchV5_pages.json、discovery_all.json、detail_24233.html、detail_24246.html |

## 3. 契约实现要点

- **searchV5 POST**：`jsondata`(urlencoded JSON 串) → ASMX XML `<string>` 包裹 → 内层信封
  `[total,pages,cur,size,code,rows[]]`；行单元格逐一 urllib unquote。
- **分页至空页**：不信任 `total`（实测声称 21 vs 去重后 16 唯一 id）。
- **客户端 date 门**：`IsHistory` 0/1 同返未来，过去/未来以解析日期 vs `today` 客户端强制；
  解析不出具体日期/时间的 session 一律丢弃，不猜。
- **粗滤 `音乐会`**：仅作为初筛，最终 music_scope 由既有 classifier 决定（实证：音乐剧《五味人生》/《音乐剧明星》
  在音乐会桶内被 classifier 判 NON_CLASSICAL，阿隆索钢琴、木管五重奏判 CLASSICAL）。
- **venue/hall split**：实验剧场/歌剧厅/多功能厅；discovery 用 `+` 分隔、详情用空格，`split_venue_hall` 双兼容；
  覆盖 build_event 派生值 + event_id 重算（镜像 SHOAC 覆盖模式）。
- **详情补全**：`演出曲目Programme`(CN+EN 结构化块)、performer 散文(锚 `id="page-text"`，跳过票务 meta token)、
  干净 `票价：`、source_url→`https://www.gzdjy.org/piao/4/<id>.html`。
- **ticket_status 严格保守（Task A §8）**：per-scene `GetStrPriceInfoByTicketId` 本会话空 → 永不伪造 ON_SALE；
  仅显式负态 `HidStateId==3`（停售）映射 NOT_ON_SALE，其余恒 UNKNOWN。

## 4. 测试结果

- 新增定向: **tests/test_gzdjy_adapter.py → 25 passed**（chordin_event_crawler/ 内与仓库根均全过）。
  覆盖：envelope/URL 解码、行映射、总数量不可靠、音乐会预滤、中文日期(单/多时刻/多日/日区间)、
  每具体 session→独立 Event、canonical F-id event_id 唯一、venue/hall split、详情 program/performer/price/source_url、
  票态保守 UNKNOWN(绝不 ON_SALE)、客户端过去门、classifier 权威性、None scope→NEEDS_CHECK 如实。
- 全量回归: **1590 passed, 2 failed, 3 skipped**。
  - 2 failed 均为既有、与本改动无关（非 gzdjy 文件）：
    - `test_success_via_frozen_publisher`（冻结发布层，历次已知）；
    - `test_ncpa_carries_verified_concert_hall_url`（NCPA 断言 `ycxm/` 旧期望，M6 已栏目级 `ycgp_220/`，陈旧断言）。
  - 零新增失败。改动中途针对分离出的 1 个真实 bug（month=13 impossible → 无猜丢弃）修在 `_days_in_month`
    （返回 0），随后 25 全绿。

## 5. 离线 Runtime 结果（完整链路确认）

```
=== run_gzdjy (task-A, OFFLINE) ===  today 2026-12-02
RUN_ID        f997db94657f41b6ac0f943ef70c5f7b
EVENTS_RECORDED: 9
REBUILD_STATUS=OK  runs_rebuilt=1  observations=9  events_projected=9
```

审计 NDJSON 证据：run_header(STARTED) 先于一切 event 写入；结尾 run_meta
`{"outcome":"ok_with_output","events_emitted":9,"page_errors":0}` = **State C 正常终止**。

投影 9 事件（9 唯一 event_id，零重复）：

| date | time | venue/hall | scope | status | ticket | rec |
|---|---|---|---|---|---|---|
| 2026-12-18 | 19:30 | 广州大剧院/实验剧场 | CLASSICAL | VERIFIED | UNKNOWN | 1 |
| 2026-12-25 | 19:30 | 广州大剧院/实验剧场 | CLASSICAL | VERIFIED | UNKNOWN | 1 |
| 2026-12-31 | 19:30 | 广州大剧院/实验剧场 | NON_CLASSICAL | VERIFIED | UNKNOWN | 0 |
| 2026-12-31 | 22:30 | 广州大剧院/实验剧场 | NON_CLASSICAL | VERIFIED | UNKNOWN | 0 |
| 2027-01-01 | 19:30 | 广州大剧院/实验剧场 | CLASSICAL | VERIFIED | UNKNOWN | 1 |
| 2027-01-02 | 19:30 | 广州大剧院/歌剧厅 | NON_CLASSICAL | VERIFIED | UNKNOWN | 0 |
| 2027-01-03 | 14:30 | 广州大剧院/歌剧厅 | NON_CLASSICAL | VERIFIED | UNKNOWN | 0 |
| 2027-01-03 | 19:30 | 广州大剧院/歌剧厅 | NON_CLASSICAL | VERIFIED | UNKNOWN | 0 |
| 2027-01-10 | 19:30 | 广州大剧院/歌剧厅 | None | NEEDS_CHECK | UNKNOWN | 0 |

- 多场次正确拆分：24245→2 场(19:30/22:30 同日)，24233→3 场(1/2 + 1/3×2)。
- 3 条 CLASSICAL VERIFIED 可推荐（rec=1），含 discovery-only 路径（字段齐全）。
- None scope(维也纳皇家爱乐)如实 NEEDS_CHECK，不进推荐。

## 6. 未解决问题 / 已知限制 / 真实运行限

1. **per-scene 票态仍为空（唯一真实阻塞）**：`GetStrPriceInfoByTicketId` 在预售+在售项均返空数组，
   故 ticket_status 恒 UNKNOWN，ON_SALE 永不出现。适配器已按诚实映射处理，但 recommendable 将不含票态为 ON_SALE 的项
   （对推荐计数是中性偏保守）。正售项复探已立项（DP-1）未执行——本任务未再打该接口。
2. **真实 `--real` 运行未执行**：本任务按验收只要求执行离线 Runtime（已做，链路可用）。`fetch_discovery`/
   `fetch_detail_page`/`get_now_timestamp` 真网函数已实现但未在本任务实采；real 模式对每节目失败记录并跳过，
   discovery 级失败 State A 中止。
3. **发现完整性未设防**：分页至空页 + 去重，但源端若有第三类分页漂移不设防（沿用既有单源惯例）。
4. NCPA 陈旧断言失败为范围外既有，未改。
5. cluster 边界：venue/hall 仅识别 KNOWN_GZDJY_HALLS（实验剧场/歌剧厅/多功能厅），其他厅串不拆。

## 7. 交付状态

不发布正式 delivery、不动 current_run.json（Task A 边界）。新增文件不再触碰任何 Frozen 文件。
后续正式发布需 owner 授权（含真实 --real 复验 + 决定 3 条推荐是否入链）。
