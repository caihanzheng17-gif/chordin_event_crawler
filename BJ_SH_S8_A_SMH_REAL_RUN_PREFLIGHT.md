# BJ-SH-S8-A — 上海音乐厅（SMH）真实运行前只读预检

- 日期：2026-11-22
- 性质：**只读预检**。未访问网络、未执行真实采集/重建/发布、未修改/新增任何文件（本报告除外）、未改动 adapter/harness/分类/Event Schema/Frozen Core/推荐逻辑、未运行其他来源、未添加防御层/框架。
- 依据：`BJ_SH_S7_SHANGHAI_SOURCE_PRIORITY_AUDIT.md`（首选来源 SMH）。
- 结论：**READY_WITH_CONCERNS**（详见 §8）。

---

## 1. real 模式源码证据（实际读取）

**Harness 分支**（`scripts/run_shanghai_music_hall.py`）：
- L177-189：`if args.offline:` → 注入 `_OfflineFixtures`；**`else:` → `events = smh.id_walk(start=args.start, future_only=args.future_only, today=today, empty_limit=args.empty_limit)`（未传 `fetch`）**。
- 故**不带 `--offline` 时确走真实路径**。

**adapter**（`sources/shanghai_music_hall.py`）：
- `id_walk` L395：`fetch = fetch or fetch_detail` → **默认真实 HTTP fetch**。
- `fetch_detail` L354-365：`url = f"{BASE_URL}{DETAIL_PATH.format(id=project_id)}"`，`urlopen(Request(...))`，`timeout=20`，状态非 200 或网络错误 → 抛 `MusicHallError`。
- `_ok` L113-115：`code==20000` 且 `data.project` 存在才算解析成功。

**证据确凿：不带 `--offline` 即调用真实 HTTP。**

---

## 2. 实际 HTTP 请求范围

- **URL**：`GET https://www.shanghaiconcerthall.com.cn/api/project/{id}/detail`（BASE_URL + DETAIL_PATH）。
- **参数**：路径参数 `{id}`（项目 id）；无查询参数、无分页（每次一个项目 detail）。
- **超时**：`timeout=20s`（`fetch_detail`）。请求头：`User-Agent: Chordins-Event-Crawler/1.0`、`Accept: application/json`。
- **遍历行为**：`id_walk(start=1, …)` 从 `start` 向上逐 id 探测（每次一个 GET）；仅当**连续 `empty_limit`（默认 `ID_WALK_EMPTY_LIMIT=10`）个 id `not _ok`（无 project/异常）** 才停止；能解析的 id（即便无未来场次）会重置计数。非固定上界，向上无硬顶，但会在真实 id 尾部后约 10 个空 id 处停止。
- **网络规模（关键 concern）**：从 `--start=1`（默认）算起会遍历每个现存 id（约至 700+），**每个 id 一次 GET，总量约为现存 id 数（数百到上千）**——是完整目录发现的设计行为，但网络足迹大。可用 `--start` 移到已知活跃尾部附近以收敛规模，代价是可能漏掉更低 id（见 §7）。

---

## 3. 日期窗口与采集边界

- **时区**：`_epoch_to_cn_dt` 将 eventDTOS.startTime（epoch-ms）按 **Asia/Shanghai（固定 +08:00）** 转成 `YYYY-MM-DD HH:MM`，不依赖宿主时区（L118-133）。
- **历史过滤**：`future_only=True`（harness 默认）→ 仅保留 `event.event_date >= cutoff` 的事件；`cutoff = today or date.today()`（L396）。**会剔除过去场次**。
- **上界**：`id_walk` **无上界窗口过滤**——`today+30` 之后的事件同样被采集入库（INCLUDED vs OUTSIDE_WINDOW 由下游 `recommendation_filter` 于发布时判定）。这与 BMH 的月份级采集一致：采集层保留，过滤层排除。
- **`today` 注意**：`--today` 缺省用宿主 `date.today()`；SMH 事件为 CN 时区。为对齐，建议显式 `--today` 传 CN 本地日期（见 §6）。

---

## 4. 输出目录与覆盖风险

- **`--audit-dir`（必填）**：`audit_log.start(directory=…)` 写入**新唯一文件名** `上海音乐厅-{run_id}.ndjson`（新随机 run_id，不改写既有 NDJSON）。**但 `sqlite_store.rebuild` 会读取该目录下所有 `*.ndjson`**（L334-335 sorted glob）→ **必须用全新空目录**，否则会把历史 run 一并投影。
- **`--out`（必填）**：`sqlite_store.rebuild(out_path)` 写 `out_path+".tmp"` 后**原子 `os.replace` 覆盖目标** → **必须指向不存在的全新路径**，否则会覆盖既有 SQLite。
- **建议隔离运行目录**：`.smh_real_run_20261122/`（已核验当前不存在、无碰撞），内含 `audit/`（NDJSON 落点）+ `shanghai_music_hall.sqlite`。
- **现有 SMH 产物**：仓库中**无任何 SMH 真实运行目录或 SQLite**（仅有 offline 测试），故无既有产物可被覆盖；用全新目录即完全隔离。

---

## 5. 唯一建议执行命令

（**本任务不执行**；仅供明确授权后使用。PYTHONUTF8=1 保证 stdout UTF-8，不影响 CSV/数据。）

```
PYTHONUTF8=1 python3 scripts/run_shanghai_music_hall.py \
  --audit-dir .smh_real_run_20261122/audit \
  --out .smh_real_run_20261122/shanghai_music_hall.sqlite \
  --today 2026-11-22 \
  --start 660 \
  --empty-limit 10
```

- **不带 `--offline`** → 走真实 HTTP `id_walk`（§1）。
- **`--start 660`**：从已知活跃尾部（doc：未来事件约 669–694）前一点起走，收敛网络足迹；若需完整目录发现，可改 `--start 1`（代价为更大网络量，见 §7）。
- **`--today 2026-11-22`**：CN 本地日期锚点；`future_only` 过滤过去场次。
- **全新隔离目录** `.smh_real_run_20261122/`（audit + sqlite 均已核验不存在）。
- 推荐后核对：NDJSON 仅 1 个、SQLite 3 表、events/observations 计数、`data_status/music_scope/is_recommendable` 分布。

---

## 6. 预期执行结果与核验指标

**预期产物**：
- NDJSON：`audit/上海音乐厅-{run_id}.ndjson`（run_header + N 事件 + run_meta；`source=上海音乐厅`）。
- SQLite：`.smh_real_run_20261122/shanghai_music_hall.sqlite`（crawl_runs/observations/events 3 表）。
- harness 打印 `REBUILD_STATUS=OK`；`ok_with_output`（若有事件）或 `ok_zero`（若无在售未来场次）。

**核验指标（发布后/审计用）**：
- `PRAGMA integrity_check=ok`；events 与 observations 的 event_id 集合一致、无悬空。
- **recommendable**：`is_recommendable = data_status==VERIFIED AND music_scope==CLASSICAL`（`pipeline/recommend.py`）；VERIFIED 需 date/time/city=上海/venue=上海音乐厅/name/scope 六字段齐（`pipeline/validate.py`）。
- **窗口**：`recommendation_filter.classify(row, today)`决定 INCLUDED（`[today, today+30]` 闭区间）；SMH 事件 city=上海∈CITY_TZ，不会因城市被 NEEDS_REVIEW。
- 期望：SMH 真实在售未来场次经完整字段 → VERIFIED+CLASSICAL → 窗口内 INCLUDED 高概率出现上海推荐。

---

## 7. 未确认事项与风险

1. **网络足迹（主要 concern）**：`id_walk` 从 `--start` 向上逐 id 一次一 GET；`--start 1` 会遍历全部现存 id（数百至上千次 GET）。建议 `--start 660` 收敛但**可能漏掉更低 id 的事件**（发现完整性折衷）。此为 adapter 既有设计（完整目录遍历），非缺陷，但真实运行前需明确取舍。
2. **`--start` 选择未实证**：doc 称活跃 id 约 669–694，但未在本次核验；若真实尾部已移动，`--start 660` 可能偏高/偏低。需接受「以 660 起始」或改 `--start 1` 保证完整发现。
3. **`--out` 覆盖**：必须为不存在路径（rebuild 原子覆盖）；若误指既有 DB 会覆盖——命令已用全新路径规避。
4. **`--audit-dir` 必须全新空目录**（rebuild 读该目录全部 ndjson）；命令已用全新 `audit/`。
5. **网络可用性/源端 404/限流**：真实 `fetch_detail` 依赖线上 API 可达；若大面积失败会以 `ok_zero`/`full_failure` 收尾（三态已处理），不产生推荐。
6. **未来推荐窗口时效**：SMH 事件日期以真实在售为准；若某场次距 `--today` 超过 30 天，会被下游判 OUTSIDE_WINDOW（采集层保留、过滤层排除，属设计行为）。

---

## 8. 最终结论

**READY_WITH_CONCERNS**

- **READY 依据**：SMH harness 的 **real 模式已确证存在且可执行**（不带 `--offline` → `id_walk` 默认真实 `fetch_detail` GET）；adapter 字段完整（date/time/venue=上海音乐厅/venue_hall/price/ticket），fixture 已实证 `VERIFIED+CLASSICAL+recommendable`；可用**现成 harness、0 行新代码**完成一次真实运行；输出用全新隔离目录无覆盖风险。
- **CONCERNS（非阻断，执行前明确）**：
  1. 真实运行网络足迹大（`--start` 决定遍历范围；`--start 1` 全目录遍历，`--start 660` 收敛但可能漏低 id）；
  2. `--out`/`--audit-dir` 必须全新（避免覆盖/混入库），命令已规避；
  3. 需接受线上 API 可用性与真实在售场次的不确定性（失败以三态收尾，不产推荐）。
  4. 本预检给出的 `--start 660` 为建议值，未经真实核验，执行前由授权方确认是否接受该发现完整性折衷。

明确：本任务仅授权预检，未授权真实运行；未修改任何代码使其「通过」。
