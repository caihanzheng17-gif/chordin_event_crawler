# M6 — LeYou Detail Bridge 真实运行验证报告

- 日期：2026-11-23
- 性质：**一次真实运行验证**（`scripts/run_leyou_shanghai.py --detail`，today=2026-11-23，全新隔离目录）。未修改任何代码/adapter/Event Schema/Frozen Core/推荐逻辑；未修改正式 Runtime；未进行主链发布；**未改变 current pointer**；未重试 SSO；未使用 SHA-256/哈希/文件指纹。只运行一次，未重试、未清理旧数据。
- **结论：PASS。详情桥接显著改善数据完整度与可推荐产出（0 → 9 VERIFIED，0 → 4 窗内 INCLUDED）。** program/performers 仍缺失（源端真实限制）。未做主链接入，已停止等待审查。

---

## 1. 运行方式确认（不改代码）

`scripts/run_leyou_shanghai.py` 已具备 `--detail` 开关（opt-in detail bridge），CLI 参数确认无改动。执行命令：

```
PYTHONUTF8=1 python3 scripts/run_leyou_shanghai.py \
  --detail \
  --audit-dir .m6_leyou_detail_run_20261123_134922/audit \
  --out    .m6_leyou_detail_run_20261123_134922/leyou.sqlite \
  --today  2026-11-23 \
  --search-key 音乐会 --site-code cn --site-id 4 --size 100
```

- 全新隔离目录 `.m6_leyou_detail_run_20261123_134922/`（运行前为空，确认无覆盖）。
- 历史 `.m4_s3_s3_leyou_run_20261117/`（11-17，330 条）原样未动（mtime 未变）。
- 运行输出：`DISCOVERY=COMPLETE`，`DETAIL=DEGRADED`（`calls=362 success=359 no_supplement=3 failures=0`），`EVENT_BUILD=OK`，`REBUILD_STATUS=OK`，exit 0，`EVENTS_RECORDED=344`。

---

## 2. 重点验收结果

### 2.1 audit / SQLite

| 项 | 实测 | 结果 |
|---|---|---|
| audit replay | `status=complete`, `corrupted_lines=0`, event_rows=344 | ✅ |
| SQLite integrity | `PRAGMA integrity_check` → `ok` | ✅ |
| crawl_runs / observations / events | 1 / 344 / 344 | ✅ |

### 2.2 与原 330 条数据对比（直接读 NDJSON/SQLite）

| 字段 | 原 330（DISCOVERY-only） | **本次 --detail（344）** | 变化 |
|---|---|---|---|
| 无事件数 | 330 | 344 | +14（窗口后移保留更多未来场次） |
| 有日期 event_date | 31 | 28 | — |
| **有时间 start_time** | 0 | **24** | **0 → 24** |
| **有票价 ticket_price** | 0 | **341** | **0 → 341** |
| **VERIFIED** | 0 | **9** | **0 → 9** |
| CLASSICAL | 140 | 149 | +9 |
| **is_recommendable** | 0 | **9** | **0 → 9** |
| program | 0 | 0 | 仍为 0（源端无） |
| performers | 0 | 0 | 仍为 0（源端无） |

### 2.3 推荐窗内 INCLUDED 数量（用冻结 `recommendation_filter.classify`，today=2026-11-23）

9 条 recommendable（全 VERIFIED+CLASSICAL）中：
- **INCLUDED = 4**（2026-11-28、12-05、12-09、12-12）
- OUTSIDE_WINDOW = 5（12-25 / 12-31×2 / 2027-01-13 / 01-16，均在窗后）

4 条 INCLUDED：
1. 2026-11-28 10:00 — 东方市民音乐会：向未来——春天少年合唱团成立三十周年系列音乐会（上海东方艺术中心，¥80）
2. 2026-12-05 19:15 — 无声之声——张楚晗音画钢琴独奏音乐会（上海交响乐团，¥80–380）
3. 2026-12-09 19:30 — 扬·利谢茨基钢琴独奏音乐会（上海交响乐团，¥180–480）
4. 2026-12-12 19:45 — 春花秋月与浪漫小径 中法声乐作品专场音乐会（上海东方艺术中心，¥80–300）

（这些事件 `ticket_status=UNKNOWN`、`ticket_saleable=False` 属源端如实，不虚标。）

### 2.4 program / performers 是否仍缺失

**仍然缺失**（recommendable 事件中 program=0、performers=0；全 344 条同样 0）。根因是源端（Meet-in-Shanghai Discovery 与 Detail 页）均无节目/演出者字段——真实源限制，无法靠此 bridge 修复，也未编造。CLASSICAL 判定依赖标题+本 bridge 补的时间/价格。

---

## 3. 详情桥接实际命中率及失败原因

- **命中率：359 / 362 = 99.2%**（`success`），即 359 个 record 获得有效 supplement（时间或价格，`_has_valid_supplement` 语义），仅 **3** 个 `no_supplement`（返回 DetailInfo 但无匹配日期时间、且无价格可补），**0** 个网络/解析失败（`failures=0`）。
- **失败原因（3 条 no_supplement）**：detail 无与该 record 具体日期匹配的 `时间段`（或 detail 无价格）→ 依 M3-S2-S2 §二-2 不算请求错误，属「无有效补充」。非网络故障。
- Detail 状态 `DEGRADED`（部分成功 + 部分 no_supplement），诚实上报，不影响产出。

---

## 4. 与原数据差异小结

| 差异 | 说明 |
|---|---|
| 事件数 330→344 | 窗口后移 + 更多未来在售场次；非数据损坏 |
| time 0→24 | **detail bridge 把具体时刻合入 dated 记录**（核心改善） |
| price 0→341 | **bridge 补票价**（源端 price 全覆盖） |
| VERIFIED 0→9 | **bridge 使 date+time+venue+title 达标 → VERIFIED** |
| 可推荐 0→9 / INCLUDED 0→4 | **真实可推荐产出从 0 变为 4 条窗内** |
| program/performers 0→0 | 源端无，无法改善，未伪造 |

---

## 5. 验收结论

**PASS**
- audit replay complete / corrupted_lines=0 ✅；SQLite integrity=ok ✅。
- 详情桥接**实际命中率高（99.2%）**，把真实可推荐产出从 **0 提升到 4 条窗内 INCLUDED**（+9 VERIFIED、+24 带时间、+341 带票价）。
- program/performers 仍缺失（源端真实限制，已如实报告，不绕过）。
- **未修改主链 / 未发布 / current pointer 未变**（`20261122-200653-154955` 原样）；历史 330 运行未覆盖；仅在隔离目录 `.m6_leyou_detail_run_20261123_134922/` 产出真实 NDJSON+SQLite。

**边界声明**：本轮只做一次真实运行验证（`--detail`），未做第二阶段主链接入/发布整合；已停止，等待审查。后续如需将该 4 条真实 LeYou 推荐并入主推荐链，应作为单独授权步骤评估。
