# M7 无锡保利平台来源接入（wxdjy.polyt.cn Adapter + Runner）

- **日期**：2026-12-18
- **任务**：DP「M7 无锡双来源接入与隔离 M4 验证」Phase 2 —— 保利运营的无锡场馆矩阵
  `wxdjy.polyt.cn` 正式 Discovery Adapter / Runner / Registry。
- **性质**：隔离接入（代码 + fixtures + Runner + Registry + 测试）；**未发布正式数据、
  未切 `current_run`**。
- **基线**：HEAD = `6ab97cc`。

---

## 一、来源与契约（recon 实测，非假设）

`wxdjy.polyt.cn` 是保利（Poly）运营的无锡场馆票务平台前端（Vue SPA `thpc-web`），聚合
**无锡大剧院 / 无锡交响音乐厅 / 宜兴保利大剧院 / WOOBOX 艺术空间** 等多场馆。后端提供公开
JSON 接口（带标准 `Channel:theatre_pc` + `Flagship-Store:true` + `City-Code:320200` 头即
200；缺头才触发 `code 1038 未查询到分销渠道`）：

| 层 | 接口 | 关键字段 | 证据 |
|---|---|---|---|
| 发现 | `GET /good/floor-bill-board` | `billboardDtos[].billboardInfoDtos[].billboardProducts[]`：`productName`(标题)、`placeCname`(场馆)、`showStartToEndTime`、`minPrice/maxPrice`、`productId` | 当日真实 16 个无锡产品 |
| 详情 | `GET /good/shows/{productId}` | `data.showInfoDetailList[]`：`showTime`(完整 `YYYY.MM.DD 星期X HH:MM`)、`placeCname/venueName`(场馆)、`showStatusName`(票态标签)、`ticketPriceList`、`showId` | 当日实测 17 个产品 |
| （可选）| `GET /good/project/detail/{productId}` | 项目标题/简介 | 未用于本轮 Event |

**关键突破**：`showTime` 直接给**完整绝对日期 + 开演钟点**（Asia/Shanghai 墙钟）→ 保利源
可构建**完整 VERIFIED Event**（区别于 HPO 的「只给日期」）。

---

## 二、Adapter 设计（`chordins_core/sources/wxdjy.py`）

- `PolyProduct`（发现层）：`product_id / title / place_cname / show_start_to_end /
  min_price / max_price / source_url`；`discovery_identity() = productId`（稳定身份）。
- `PolySession`（详情层）：`show_id / show_datetime / show_time_raw / place_cname /
  venue_name / address / status_name / price_json`。
- `parse_billboard(text)`：解析 floor-bill-board，**按 `cityCode==320200` 只取无锡产品**
  （榜单可能混入邻市/全国条目）。
- `parse_shows_json(text)`：解析 `good/shows`，`_parse_show_datetime` 把
  `"2027.01.03 星期日 19:30"` → `"2027-01-03 19:30"`（只接受日期+钟点同现；缺一 → 留
  发现层不产 Event）。
- `build_event_for(product, session)`：调冻结 `build_event`，`raw_date_text` =
  session.show_datetime（绝对），`raw_venue_text` = placeCname，`raw_title` =
  product 标题（含【自营】/【合作】前缀，保留来源原始信息），`raw_program_text` =
  标题（无独立节目单时的诚实回退），`raw_ticket_status=None` → ticket_status=UNKNOWN。
- `build_all(...)`：billboard 发现 → 每产品详情（逐场）→ 去重 → 冻结 Event 链。

**诚实证据边界**：
- **VI. 时间**：只有 `showTime` 同时含日期+钟点才建 Event；缺则留发现层，绝不猜。
- **票态**：`showStatusName='售票中'` + `stopSale=True` 的歧义 → **不据之断言 ON_SALE**，
  `ticket_status` 恒 `UNKNOWN`（保留 UNKNOWN 信号，不虚构）。
- **music_scope**：冻结 `classify` 裁决（adapter 绝不自行标 CLASSICAL）。国际乐团（圣彼得堡
  爱乐/维也纳之声）title 仅「爱乐/新年音乐会」等泛词、无曲目 → classify 不判 CLASSICAL →
  诚实停在 NEEDS_CHECK（非 VERIFIED → 不可推荐）。
- **跨界钢琴**：克莱德曼/马克西姆 title 含「钢琴/演奏会」→ classify 判 CLASSICAL →
  VERIFIED，但 M4-S3 预存冻结 CROSSOVER 机制对艺人命中行标「艺人单独命中，待人工复核」，
  不静默默认推荐。
- **同 product 多场**（如《垂虹别意·唐寅》12-31+01-01）→ 每场一个 Event。

---

## 三、Runner（`scripts/run_wxdjy.py`）

与 `run_zjso` / `run_hpo` 同构：`floor-bill-board` → 每产品 `good/shows` → `build_event_for`
→ **历史门**（丢弃 before-today）→ `audit_log.start/append_event/finish` →
`sqlite_store.rebuild → --out`。默认 offline（fixtures/wxdjy/*.json，无网络），`--real`
走官网；`--today` 注入历史门边界。仅写 `--audit-dir` 与 `--out` 隔离路径，不触碰正式数据/
指针。

### Fixtures（`chordins_core/fixtures/wxdjy/`，18 文件，当日真实采集）
`floor_billboard.json`（16 无锡产品）+ `shows_{productId}.json`（17 个产品的逐场详情，
含被 recon 点名的圣彼得堡爱乐 10091700 / 维也纳之声 9834300 / 马克西姆 9921200 /
克莱德曼 9786200 / 天方夜谭 10204100 等）。

---

## 四、Registry

`default_registry()` 尾部新增：

```python
SourceCapability(source="wxdjy", name="无锡保利平台 (无锡大剧院等)", category="Discovery",
                 cities=("无锡",), can_discover_hong_kong=False,
                 discovery_kinds=(KIND_CONCRETE_STOP,), run_frequency="offline/real (run_wxdjy.py)",
                 basis="... M7_WUXI_CITYWIDE_CLASSICAL_SUPPLY_RECON_20261218.md (platform-backend)"),
```

---

## 五、隔离运行结果（offline，today=2026-12-18）

```
RUN_ID 01f8ed96…
EVENTS_RECORDED: 23
REBUILD_STATUS=OK  runs_rebuilt=1 observations=23 events_projected=23
```

| 维度 | 值 |
|---|---|
| 发现层产品数（无锡） | 16 |
| 历史门后 Event 数 | 23（含多场产品展开） |
| CLASSICAL / VERIFIED / NEEDS_CHECK | 4 / 7 / 16 |
| is_recommendable（VERIFIED AND CLASSICAL） | 4 |
| ticket_status | 全 UNKNOWN（不虚构在售态） |

样本（被 recon 点名，均真实）：圣彼得堡爱乐（2027-01-03 19:30，无锡交响音乐厅）——
title 无曲目证据 → NEEDS_CHECK 非 VERIFIED；马克西姆（2027-01-24，无锡大剧院）——跨界钢琴
→ classify CLASSICAL+VERIFIED，M4-S3 标「待复核」；克莱德曼（2026-12-20）同理。

---

## 六、结论

无锡保利平台 Adapter/Runner/Registry 就绪且真实。**国外巡演古典的曲目级证据不在保利
标题面** → 圣彼得堡爱乐/维也纳之声停在 NEEDS_CHECK（诚实），跨界钢琴进 M4-S3 复核流；
`is_recommendable` 语义不变。
