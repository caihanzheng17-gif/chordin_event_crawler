# M7 无锡交响乐团官网 REST 来源接入（wuxisymphony.com Adapter + Runner）

- **日期**：2026-12-18
- **任务**：DP「M7 无锡双来源接入与隔离 M4 验证」Phase 3 —— 无锡交响乐团官网
  `wuxisymphony.com` 正式 Discovery Adapter / Runner / Registry。
- **性质**：隔离接入（代码 + fixture + Runner + Registry + 测试）；**未发布正式数据、
  未切 `current_run`**。
- **基线**：HEAD = `6ab97cc`。

---

## 一、来源与契约（recon 实测，非假设）

官网 SPA 的节目数据走公开 REST（ICP备2023043664号-3）：

```
GET /intertidwebapp/customRest/query?chanId=37&pageNum=1&pageSize=1000&orderby=concerttime_new asc
```

返回 JSON `list.topics[]` 为真实逐场音乐会（recon + 当日实测 2026-12-18，76 条 topic）：

| 字段 | 值 | 证据 |
|---|---|---|
| `concert_title` | 标题（含节目主题/曲目） | ✅ |
| `concerttime_new` | 完整 `YYYY-MM-DD HH:MM:SS` 开演时间（Asia/Shanghai） | ✅ |
| `concert_address` | 场馆（无锡大剧院（歌剧厅）/无锡交响音乐厅/黑匣子…） | ✅ |
| `concert_type` | 来源自标（交响乐/室内乐） | 仅原始字段 |
| `concert_staff` | 艺术家（乐团/指挥/独奏/合唱…） | ✅ |
| `Info` | 曲目单 HTML（作曲家+作品） | ✅ |
| `concert_synopsis` | 简介 | ✅ |
| `buyTickets` | 官方售票链接（多指向保利优秀票档 productId） | 参考字段 |
| `id` | 来源稳定身份 | ✅ |

**独有优势**：`Info` 为真实曲目单（如拉赫玛尼诺夫《c小调第二钢琴协奏曲》、贝多芬、莫扎特
等）→ 冻结 `classify` 可诚实判 CLASSICAL；`concerttime_new` 给完整钟点 → 可建 VERIFIED。

---

## 二、Adapter 设计（`chordins_core/sources/wuxisymphony.py`）

- `WuxiConcert`（发现/逐场）：`id / title / event_datetime / datetime_raw / venue /
  concert_type / staff / programme / synopsis / buy_tickets / source_url`；
  `discovery_identity() = id`；`is_wuxi_venue()` 城市门。
- `parse_query(text)`：解析 topics，`_strip_html` 去 HTML 保留曲目文本；`_parse_datetime`
  把 `2024-01-01 19:30:00` → `2024-01-01 19:30`（缺钟点/占位 → None，不猜）。
- `build_event_for(concert)`：调冻结 `build_event`，`raw_date_text` = event_datetime（绝对），
  `raw_venue_text` = concert_address，`raw_performer_text` = concert_staff，
  `raw_program_text` = Info 去 HTML 曲目文本（无则回退标题），`raw_ticket_status=None` →
  UNKNOWN。
- `build_all(...)`：REST → 无锡场次 → 每场 Event（冻结链）。

**诚实证据边界**：
- **城市门**：只保留**无锡场馆**场次；巡演停靠（上海保利大剧院/苏州保利大剧院/宜兴雅达剧院
  等）是外地场次，不归 city=无锡，排除。`is_wuxi_venue()` 对含「上海/苏州/宜兴…」场馆排除。
- **时间**：`concerttime_new` 缺钟点/占位 → 不产 Event（留发现层，不猜）。
- **music_scope**：冻结 `classify` 据真实曲目/艺术家/标题裁决；来源自标 `concert_type`
  （交响乐/室内乐）**不直接写入 music_scope** —— 乐团自称其演出为交响乐属反射性标签，
  非独立证据（与 HPO/SnPAC 同一纪律）。
- **票态**：`buyTickets` 链接不构成在售态证据 → `ticket_status` 恒 UNKNOWN（不虚构）。
- 不跨来源合并权威 Event（见 §五）。

---

## 三、Runner（`scripts/run_wuxisymphony.py`）

同构 `run_zjso` / `run_wxdjy`：`chanId=37` REST → `parse_query` → `build_event_for` →
**历史门**（丢弃 before-today）→ `audit_log` → `sqlite_store.rebuild → --out`。默认
offline（fixtures/wuxisymphony/query_chan37.json，无网络），`--real` 走官网；`--today`
注入历史门边界。

### Fixture（`chordins_core/fixtures/wuxisymphony/query_chan37.json`）
当日真实全量 76 条 topic（301,604 bytes），保留原始 `list.topics` 结构。

---

## 四、Registry

`default_registry()` 尾部新增：

```python
SourceCapability(source="wuxisymphony", name="无锡交响乐团 WuxiSymphony", category="Discovery",
                 cities=("无锡",), can_discover_hong_kong=False,
                 discovery_kinds=(KIND_CONCRETE_STOP,), run_frequency="offline/real (run_wuxisymphony.py)",
                 basis="... M7_WUXI_CITYWIDE_CLASSICAL_SUPPLY_RECON_20261218.md (customRest chanId=37)"),
```

---

## 五、跨来源不双计（关键验证）

《天方夜谭》（2027-01-16 19:30，无锡交响音乐厅）在**双渠道**出现：wuxisymphony（chanId=37，
真实曲目 → CLASSICAL）与保利 wxdjy（productId `10204100`，`buyTickets` 链接即指向它）。经
**冻结 F 身份**（`make_event_id`）：事件全字段具体（日期/钟点/城市/场馆/名称）→ **canonical
F id 忽略 source/source_url** → 两个来源产出的《天方夜谭》收敛为**同一事件 id**
（`3d31ce9fc2036cc1`），不重复推荐、不双计（见 `test_cross_source_tianfangyetan_shared_f_id`）。
这是跨来源**正确去重**而非缺陷；P（非完整）事件才以 source 前缀分流。

---

## 六、隔离运行结果（offline，today=2026-12-18）

```
RUN_ID cf83bc13…
EVENTS_RECORDED: 2
REBUILD_STATUS=OK  runs_rebuilt=1 observations=2 events_projected=2
```

| 维度 | 值 |
|---|---|
| chanId=37 topic 数 | 76（51 交响 / 11 室内） |
| 无锡场馆场次（城市门后） | 71（排除 5 条外地巡演停靠） |
| 历史门后 Event 数 | **2**（仅 2027 两场未来） |
| CLASSICAL / VERIFIED / NEEDS_CHECK | 2 / 2 / 0 |
| is_recommendable | 2 |
| ticket_status | 全 UNKNOWN |

历史门后仅存的 2 场（真实曲目 → CLASSICAL+VERIFIED，均可推荐）：
- **2027-01-01 19:30** 《2027无锡新年音乐会》—— 无锡交响音乐厅；
- **2027-01-16 19:30** 《天方夜谭》—— 无锡交响音乐厅。

（其余 69 场均 ≤2026-12-17 已过，历史门正确丢弃。）

---

## 七、结论

无锡交响乐团 REST Adapter/Runner/Registry 就绪且真实：城市门+时间+曲目证据严格、票态如实、
跨来源《天方夜谭》经冻结 F 身份收敛不双计。**这是无锡自办古典的主力、真实 Do 主源**——与保利
（外部巡演）互补，构成 recon 所述「本地乐团 + 保利场馆矩阵」双层供给。
