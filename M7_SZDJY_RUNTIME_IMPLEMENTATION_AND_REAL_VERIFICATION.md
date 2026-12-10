# M7 SZDJY 深圳大剧院 Runtime 接线与真实运行验证

- 日期：2026-12-03
- 任务：完成 SZDJY Runtime 真实运行验证（第二日续跑）
- 状态：**完成（Scenario C — 实时目录为空，如实 ok_zero）**
- 边界遵守：未改 Frozen Core / classifier / dedup / identity / CITY_TZ / 任何 adapter；未改 `M4_S3_CURRENT/current_run.json`（仍 20261201-201121-900717）；未发布正式交付；未重复全量审计；未在一次真实运行失败后反复尝试。

---

## 1. 结论摘要

| # | 验收问题 | 结论 |
|---|---------|------|
| 1 | Runtime 接线是否完成 | **是**。`scripts/run_szdjy.py` 为唯一新增 Runtime 入口，三态终止 + Route-A discovery=UNKNOWN + Route-X detail 计数 + SQLite rebuild 全部实现。 |
| 2 | 离线 E2E 是否通过 | **是**。24/24 SZDJY 测试通过（E2E 9 + adapter 15）；今日重新离线 sanity run 复现正确（today=12-03 下只保留窗内 id608 = 1 事件）。 |
| 3 | 真实运行是否成功 | **连通成功**（昨日 WinError 10061 已解除），但**数据层面为 ok_zero**（0 事件）。此为 Scenario C——源端列表页当前确实为空，非 Runtime 故障。 |
| 4 | 当前真实事件数量 | 乐团演出（catid=236）列表页 = **0 条**（列表页 `<ul>` 为空）。 |
| 5 | 数据字段和票态是否可靠 | **可靠且诚实**。从尚在线的 id608 详情页构建 Event，字段全真（12-11 / 20:00 / 深圳大剧院·音乐厅 / 180/100/50 元 / source_url 官方详情页），ticket_status 恒 UNKNOWN（无票态 token，不伪造 ON_SALE）。 |
| 6 | 是否存在需要修复的缺陷 | **Runtime 无缺陷**。唯一值得记录的是**源端 discovery 缺口**：仍存续的 id608 音乐会（12-11）已不在 catid=236 列表页展示（仅详情页可达）。属已知 Route-A discovery=UNKNOWN 限制，非本任务可改。 |
| 7 | 是否具备进入下一次正式交付的条件 | **Runtime 具备**（实现完整、离线+真实均验证、无回归）；但因当前源列表页为空，**SZDJY 现阶段不贡献任何真实推荐事件**。是否进入正式交付取决于产品对「源列表空 + 详情页仍存活」库存的口径，本任务不裁决、不发布。 |

---

## 2. 背景回顾

前一工作日（2026-12-02）：
- Phase 1 核对：`sources/szdjy.py`（2026-10-13）adapter 完整；catid=236 乐团演出 scope；venue 钉 深圳大剧院 + 厅（音乐厅/大剧场）；票态恒 UNKNOWN；票价来自 票价 字段；source_url=真实官方详情页。
- Phase 2 实现 + 离线验证 PASS：新增 `scripts/run_szdjy.py`、`tests/test_m7_szdjy_runtime_e2e.py`；离线端到端 3 事件。
- Phase 3 首次真实 run → `WinError 10061`（连接被拒）→ Runtime 正确走 State A full_failure（0 事件 / EXIT=3 / header+full_failure meta 完整）。但直接 TCP+TLS 探测 `www.szdjy.net:443` 成功 → 疑瞬时拒绝。**当日未重试，留待次日。**

## 3. 本次执行（2026-12-03）

### 3.1 Task 1 — 单次真实运行重试（仅一次，符合边界）

```
RUNDIR = .m7_szdjy_real_run_20261203
python scripts/run_szdjy.py \
  --audit-dir .m7_szdjy_real_run_20261203/audit \
  --out       .m7_szdjy_real_run_20261203/szdjy_real.sqlite \
  --today     2026-12-03
```

结果（`run_console.txt` 截取）：
```
EVENTS_RECORDED: 0
DISCOVERY     : UNKNOWN
DETAIL        : UNKNOWN
DETAIL_EVIDENCE: calls=0 valid=0 failures=0
REBUILD_STATUS=OK
  runs_rebuilt=1 observations=0 events_projected=0
```

`audit/szdjy-066007dd…ndjson`：
```
{"app_version":"run_szdjy@m7","run_id":"066007dd93fa48bb91a56864171728dc",...,"status":"STARTED","type":"run_header"}
{"events_emitted":0,"outcome":"ok_zero","page_errors":0,...,"type":"run_meta"}
```

关键点：
- **没有 RUN_ERROR / 没有 WinError 10061** → 网络已恢复（昨日瞬时拒绝已解除），`fetch_list` 成功返回 16190 字节。
- outcome = `ok_zero`（非 full_failure）、page_errors=0 → **Scenario C：实时列表页为空**，Runtime 如实终止。
- detail calls=0 → 列表无任何 show，故未触发任何详情抓取（正确）。

### 3.2 Task 2 — 结果处理（命中 Scenario C）

为证实「ok_zero 是源端真实为空、而非解析回归」，做了只读验证：

1. **重新抓取实时列表页**（`live_list.html`，16190 字节）：
   - `<title>乐团演出 - 深圳大剧院</title>` → 页面正确路由到 catid=236。
   - 面包屑 `深圳大剧院 > 乐团演出 >` 存在。
   - 列表主体 `<div class="yc_list2"><ul> … </ul>` **为空**（无任何 show `<li>`）；分页 `.page` 为空。
   - 全页 `a=show&catid=10&id=\d+` 详情链接 = **0 条**。
   - `parse_list(html)` 返回 **0 个 show**（对空列表的正确行为，解析器结构未变、无回归）。
2. **确认宕机排除**：站点可达、页面正常渲染（非 5xx / 非维护页）。

→ 结论：**源端乐团演出列表页当前确实无发布中的场次**。此为 Scenario C 的正样本，如实记录 ok_zero，不拿离线 fixture 冒充实时供给，不因此判定 Runtime 失败。

### 3.3 补充（源端 discovery 缺口观察，非缺陷）

为避免误判「源端是否真的没有未来场次」，对 fixture 中仍属未来的 id608 音乐会做了只读复探：

- 详情页 `…a=show&catid=10&id=608` **仍在线**（28596 字节）：
  - 标题：`深圳大剧院爱乐乐团2026•普及音乐会 维也纳之声——此"朱庇特"非彼"朱庇特"`。
- 用它经 `build_events_from_detail` 构建 Event，字段全真：
  ```
  event_date = 2026-12-11    start_time = 20:00
  city = 深圳    venue = 深圳大剧院    venue_hall = 音乐厅
  performers = 深圳大剧院爱乐乐团
  ticket_price = 180/100/50 元    ticket_status = UNKNOWN
  source_url = https://www.szdjy.net/index.php?m=content&c=index&a=show&catid=10&id=608
  data_status = NEEDS_CHECK
  ```
- 对照：id607（11-13，已过期）详情页仅 2345 字节 → 已失效/下线。

→ 观察：**未来场次（12-11）仍存在但不再出现在 catid=236 列表页**，只能经详情页直达。这属于**源端展示口径变化**（主办方可能已把逐场列表迁移到购票 SPA `ticket.szdjy.net` / proList，或不再维护该 news 列表），是 Route-A discovery completeness=UNKNOWN 的已知边界，**不是 SZDJY adapter 或 Runtime 的缺陷**，也非本任务范围内可改（不开发新入口）。

### 3.4 Task 3 — 交付报告

即本文档。

---

## 4. 代码与数据完整性

- **零代码改动**：`scripts/run_szdjy.py`（2026-12-02）、`sources/szdjy.py`（2026-10-13）、`tests/test_m7_szdjy_runtime_e2e.py`（2026-12-02）mtimes 均未变。
- **测试**：`tests/test_m7_szdjy_runtime_e2e.py` + `tests/test_szdjy_adapter.py` = **24 passed**（无回归）。
- **离线 sanity（今日复现）**：`--offline --today 2026-12-03` → 1 事件（仅窗内 id608；过去场次被 date 过滤），DETAIL FULL(2/2)、rebuild OK —— 证明 Runtime 链路完好。
- **current_run.json**：仍 `20261201-201121-900717`，未动。
- **未发布**：`run_szdjy` 为隔离只读运行，未触发 publish / 未进 M4 推荐。

## 5. 边界遵守清单

- [x] 不修改 Frozen Core / classifier / dedup / identity / CITY_TZ / 任何 adapter。
- [x] 不修改 `current_run.json`。
- [x] 不发布正式交付。
- [x] 不重复全量审计（仅跑 SZDJY 定向 24 测 + 离线 sanity）。
- [x] 未在一次真实运行失败后反复尝试（仅一次重试）。
- [x] 不复用 fixture 冒充真实运行；ok_zero 为真实网络结果。

## 6. 遗留 / 建议（供产品决策，非本任务执行）

1. **SZDJY 现无真实列表供给**：如需让该源持续贡献，建议对源端立项——验证 `ticket.szdjy.net` / proList 或其他入口是否能作为新的逐场发现面（独立于现有 catid=236 静态列表）。这超出「Runtime 接线 + 真实验证」授权，需另行授权。
2. **Route-A discovery=UNKNOWN 语义**已如实在 run_meta 与运行期日志体现，不作 SLA。
3. **正式交付准入**：Runtime 侧一切 READY；数据侧当前 0 候选。是否进入下一次正式交付由产品按「空源 + 详情页存活」库存口径裁决。

## 7. 证据文件

- 运行证据：`.m7_szdjy_real_run_20261203/`
  - `run_console.txt`、`audit/szdjy-066007dd….ndjson`、`szdjy_real.sqlite`
  - `live_list.html`（实时列表页，空 ul 实数）
  - `id608_detail.html`（仍存续的 12-11 音乐厅音乐会详情，字段真）
  - `szdjy_offline_sanity.sqlite` + `audit_offline_sanity/`（离线对照）
- 代码：`scripts/run_szdjy.py`（未动）、`tests/test_m7_szdjy_runtime_e2e.py`（未动）
