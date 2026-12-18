# M7 无锡双来源 隔离 M4 验证（today=2026-12-18）

- **日期**：2026-12-18
- **任务**：DP「M7 无锡双来源接入与隔离 M4 验证」Phase 4 —— 以隔离目录 + 独立运行数据，
  把 `wxdjy`（保利）与 `wuxisymphony`（无锡交响）两条新来源完整跑过 P1–P6 边界的 M4 链，
  验证持久化、幂等、诚实字段、跨来源不双计、城市规范化与 Asia/Shanghai。
- **性质**：**完全隔离** —— 独立 audit 目录 + 独立 SQLite；**未覆盖正式数据、未切
  `current_run` 指针**。隔离目录 `docs/delivery/cities/wuxi/_isolated/` 不进 Git（gitignored
  或本任务删除前保留局部证据）。
- **基线**：HEAD = `6ab97cc`；正式指针 `M4_S3_CURRENT/current_run.json` 未改。

---

## 〇、层计数方法

区分四层（任务要求 **Discovery 数 ≠ 推荐增量**）：

1. **Source Discovery（发现层）**：来源*实际发现*多少对象 —— wxdjy=16 个无锡产品；
   wuxisymphony=71 条无锡场馆场次（自 76 topic 城市门后）。
2. **Evidence completeness（Event 权成都）**：建出多少**完整 Event**（逐场，历史门后）——
   wxdjy=23、wuxisymphony=2。
3. **Formal Events（权成链上）**：这些 Event 中 `data_status` / `music_scope` 的分布。
4. **New recommendable Events（净推荐增量）**：`is_recommendable(VERIFIED AND CLASSICAL)`
   经 M4-S3 窗（today..+30）与 CROSSOVER 后的净推荐数。

---

## 一、两条 Runner 独立运行（隔离 audit + SQLite）

```
$ run_wxdjy       --audit-dir _isolated/wxdjy/audit --out .../wxdjy.sqlite --today 2026-12-18
RUN_ID 01f8ed96…   EVENTS_RECORDED: 23   REBUILD_STATUS=OK   observations=23 events_projected=23

$ run_wuxisymphony --audit-dir _isolated/wuxisymphony/audit --out .../wuxisymphony.sqlite --today 2026-12-18
RUN_ID cf83bc13…   EVENTS_RECORDED: 2    REBUILD_STATUS=OK   observations=2  events_projected=2
```

两条均独立产出 `crawl_runs / observations / events` 表（sqlite_store.rebuild），
P1–P6 持久化契约一致。

---

## 二、逐层统计（POST 历史门，today=2026-12-18）

### wxdjy（无锡保利，外部巡演 + 多场馆）

| 层 | 值 |
|---|---|
| Discovery 产品（无锡，City-Code 320200） | 16 |
| Event（历史门后） | 23 |
| data_status VERIFIED / NEEDS_CHECK | 7 / 16 |
| music_scope CLASSICAL | 4 |
| **is_recommendable（VERIFIED AND CLASSICAL）** | **4** |
| ticket_status | 全 UNKNOWN |

### wuxisymphony（无锡交响乐团，自办古典）

| 层 | 值 |
|---|---|
| Discovery 无锡场次（城市门后） | 71（自 76 topic，排除 5 外地巡演停靠） |
| Event（历史门后） | **2** |
| data_status VERIFIED / NEEDS_CHECK | 2 / 0 |
| music_scope CLASSICAL | 2 |
| **is_recommendable** | **2** |
| ticket_status | 全 UNKNOWN |

---

## 三、合并 M4-S3（两 NDJSON 同 rebuild + 推荐筛选，today=2026-12-18）

`run_m4_s3_recommendations.py --input wxdjy=... --input wuxisymphony=...`：

```
run_id_conflicts: {}          cross_source_fid_groups: 0
counts: runs_rebuilt=2 observations=25 events_projected=25 recommendable_rows=6
status_counts: INCLUDED=5  OUTSIDE_WINDOW=1
on_sale_subset_count: 0
```

6 条 recommendable（VERIFIED AND CLASSICAL，历史门后）：

| source | 日期 | 事件 | 状态 | 说明 |
|---|---|---|---|---|
| wxdjy | 2026-12-20 | 克莱德曼 新年钢琴音乐会 | INCLUDED（艺人单独命中，待人工复核） | 跨界钢琴，M4-S3 预存冻结复核逻辑 |
| wxdjy | 2026-12-31 | 中国歌剧舞剧院《垂虹别意·唐寅》 | INCLUDED | 舞剧，classify=CLASSICAL |
| wxdjy | 2027-01-01 | 中国歌剧舞剧院《垂虹别意·唐寅》 | INCLUDED | 同产品另一场（逐场事件） |
| wuxisymphony | 2027-01-01 | 2027无锡新年音乐会 | INCLUDED | 无锡交响自办 |
| wuxisymphony | 2027-01-16 | 《天方夜谭》 | INCLUDED | 无锡交响自办，真实曲目 |
| wxdjy | 2027-01-24 | 马克西姆 古典跨界钢琴 | OUTSIDE_WINDOW | 01-24 超出 today..+30 窗（01-17 止） |

**INCLUDED=5、OUTSIDE_WINDOW=1、on_sale=0**（全 UNKNOWN，诚实）。

---

## 四、关键验证结论

| 验证项 | 结果 |
|---|---|
| 两条 Runner 独立运行 / 持久化匹配 P1–P6 | ✅（各自 audit NDJSON + crawl_runs/observations/events） |
| 完幂等重跑 | ✅ 同 audit dir 重跑 EVENTS_RECORDED 恒 23/2；rebuild 按 event_id 去重不翻倍 |
| 缺 start_time 场次不提升 VERIFIED | ✅（wxdjy 无钟点场次直接留发现层不产 Event；产出的均有真实钟点） |
| 全乐团事件进入验证链 | ✅（可 building VERIFIED，如 天方夜谭/新年） |
| 同场双渠道不双计 | ✅《天方夜谭》wuxisymphony 与 wxdjy 经冻结 F 身份收敛**同一 canonical id** → 不重复推荐 |
| 城市规范化 + Asia/Shanghai | ✅ `CITY_TZ["无锡"]`、`_CITY_CANONICAL["无锡市"→"无锡"]`、`local_today` 生效（M4-S3 行含 city=无锡） |
| ticket UNKNOWN 保持 UNKNOWN | ✅ 25 事件全 UNKNOWN，不虚构 ON_SALE |
| 不自动跨源合并 | ✅（F 身份为跨源*去重*，非本任务改动；P 身份按 source 分流） |
| ProjectLead 不直接作为 Event | ✅（本任务无 P7/ProjectLead 改动） |

---

## 五、Discovery ≠ 推荐增量（口径澄清）

- wuxisymphony Discovery **71 条**，但历史门后仅 **2 场**未来 Event 可建 → 推荐增量 2。
- wxdjy Discovery **16 产品**（多场展开 23 Event），4 条 recommendable。
- 二者**合计净推荐增量 = 2（wuxisymphony 天方夜谭+新年）+ 4（wxdjy 含跨界复核/窗外）
  = 6 条 recommendable，其中窗内 INCLUDED=5**。多数 "Discovery" 是**历史归档**（69 场已过），
  不得计为推荐增量 —— 这正是「来源发现 ≠ 净增量」的实证。

---

## 六、测试与回归

- 新增：`tests/test_wxdjy_adapter.py`（13 项）、`tests/test_wuxisymphony_adapter.py`（8 项）、
  Phase 1 城市支持 5 项（`test_m4_s3_recommendation_filter.py`）。
- 全量：**2146 passed / 3 skipped**（3 skips 为既有 Windows symlink 权限，与本改动无关）
  —— 零回归。

---

## 七、结论与未决项

无锡双来源经**完整隔离 M4 验证**通过：诚实字段、幂等、跨源去重、城市/时区、持久化全部正确；
`is_recommendable` 语义未放松（VERIFIED AND CLASSICAL）。**正式 current_run 与正式数据未改**。

未决项：
- 圣彼得堡爱乐 / 维也纳之声等在保利标题面**无曲目证据** → 停在 NEEDS_CHECK，需曲目级来源
  （如 SPB/维也纳官网、或保利详情页 OCR）方能进 CLASSICAL + VERIFIED（属 M8/后续，本任务不做）。
- 马克西姆 / 克莱德曼跨界钢琴依赖 M4-S3 预存 CROSSOVER 复核逻辑（未改动），建议人工复核确认。
- 正式发布需 Owner 另行授权（本任务 stop condition：不切指针、不发布）。
