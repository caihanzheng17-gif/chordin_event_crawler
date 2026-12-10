# M7_GSO_XINGHAI_RUNTIME_ACTIVATION — 广州 GSO 与星海音乐厅存量 Adapter 激活

- 日期: 2026-12-02（today=2026-12-02, Asia/Shanghai）
- 类型: 存量 Adapter 激活（无重新来源调查/无重写 Adapter）
- 状态: **近接全完成**；**未发布正式交付**，未改 current_run / 历史归档
- 目标: 为既有 `sources/gso.py`、`sources/xinghai.py` 新增正式 Runtime 入口 `scripts/run_gso.py`、`scripts/run_xinghai.py`

---

## 结论速览

| 来源 | 本轮新增 | 测试 | 真实运行 | 有效未来场次 | 票态 | M4 消费 | 状态 |
|---|---|---|---|---|---|---|---|
| GSO | `scripts/run_gso.py` | 60(与XH合计)/全量1595 | ✅ 成功 | ✅ 25 | UNKNOWN(诚实) | ✅ 23 rec/2 INC | **READY_FOR_RUNTIME** |
| 星海音乐厅 | `scripts/run_xinghai.py` | 同上 | ✅ 成功 | ✅ 41 | ON_SALE 39/UNKNOWN 2(诚实映射) | ✅ 26 rec/11 INC(11 可购) | **READY_FOR_RUNTIME** |

状态判定：两源真实运行均获有效未来具体场次、字段/票态/M4 可消费，但**未发布正式交付** → **READY_FOR_RUNTIME**（需 owner 授权进入正式交付后再转 READY_FOR_DELIVERY）。非 BLOCKED、非 NO_LIVE_EVENTS。

---

## A. GSO

### 1. Adapter / Runtime / 测试 / fixture 现状
- Adapter: `sources/gso.py`（538 行，完整：几演季 4 series 页发现 + 逐场 detail + cast/program/price + venue 固定 星海音乐厅）
- 测试: `tests/test_gso_adapter.py`（含：venue 不被拆成 星海/音乐厅、city=广州、一页一事件、event_id 稳定、program 刻意不落库等）
- fixture: `fixtures/gso/`（4 season_*.html + 3 concert_*.html）
- 原仅 smoke: `scripts/gso_smoke.py`

### 2. 本轮实际改动文件
- **新增** `scripts/run_gso.py`（三态终止 Runtime：audit_log.start header-first → append → finish → sqlite_store.rebuild；离线 fixtures seam 跳过缺 detail fixture 的场次，--real 走 `gso.crawl_season` 实时）
- 未改 `sources/gso.py`、未改 Frozen/推荐/分类器/城市/归一/dedup/其他源

### 3. 测试结果
- GSO+Xinghai 定向 60 passed；全量 **1595 passed / 2 failed（既有无关）/ 3 skipped**，零新增回归
- 离线 Runtime: `._m7_gso_onb_off`（今天 2026-09-01）→ 2 事件 / REBUILD OK（链通用：header-first+run_meta ok_with_output）

### 4. 真实运行（._m7_gso_onb_real, RUN_ID 83908d47）
`EVENTS_RECORDED=25  REBUILD_STATUS=OK  runs_rebuilt=1  observations=25  events_projected=25`；header_first=True；run_meta ok_with_output。**0 exceptions**。
- **25 有效未来场次**（2026-12-18..2027-07-16）：乐季/新年/周日下午茶/乐聚星期三 等
- 真实字段：city=广州(25)、venue=星海音乐厅(25)、hall=交响乐厅(21)/室内乐厅(4)、conductor/soloists 正确（黄屹/余隆/丁嘉滢…）、price 真实（￥380/280/180/80…）

### 5. 字段质量与票态
- **venue 不被拆**: 0 个 星海/音乐厅 拆分（venue=星海音乐厅, hall 单列）
- scope=CLASSICAL 23 / None 2（→ NEEDS_CHECK 2，如实低验证，如 2027 新年音乐会）
- **ticket_status=UNKNOWN 25/25**：GSO 无票态 token；网上购票链接指向 404 的旧 Xinghai PHP → 仅作 BUY_URL_* 诊断，**绝不虚构 ON_SALE**（符合任务 §A.4）

### 6. M4 消费
`rebuild=PASS、recommendable_rows=23、status_counts={INCLUDED:2, OUTSIDE_WINDOW:21}、on_sale_subset_count=0`（票全 UNKNOWN → 不在可购子集，正确）

### 7. 尚存问题 / 是否阻塞
- program 刻意不落库（Adapter 已文档化的跨源合并考量，非缺陷）；不影响接入
- discovery=PARTIAL（四系列页，无站级索引）— 已知边界
- **不阻塞接入**；READY_FOR_RUNTIME

---

## B. 星海音乐厅

### 1. Adapter / Runtime / 测试 / fixture 现状
- Adapter: `sources/xinghai.py`（537 行，完整：getHotProgramList 发现 + detail + scheduleDateList + listScheduleByDate 逐场 + program/programInfo/cast/price/ticket 映射；venue 固定 星海音乐厅）
- 测试: `tests/test_xinghai_adapter.py`
- fixture: `fixtures/xinghai/`（discovery.json + 4× detail/scheduledates/sessions）
- 原仅 smoke: `scripts/xinghai_smoke.py`

### 2. 本轮实际改动文件
- **新增** `scripts/run_xinghai.py`（三态终止；离线 seam 用 Adapter 纯解析函数重建 crawl、跳过缺 detail fixture 的节目；--real 走 `crawl_program`，逐节目 try/except 记录失败）
- 未改 `sources/xinghai.py`、未改 Frozen/推荐/分类器/城市/归一/dedup/其他源

### 3. 测试结果
- 定向 60 passed；全量 1595 passed / 2 既有失败 / 3 skip，零新增
- 离线 Runtime: `._m7_xh_onb_off` → 4 事件 / REBUILD OK

### 4. 真实运行（._m7_xh_onb_real, RUN_ID 9d1e97ad）
`EVENTS_RECORDED=41  REBUILD_STATUS=OK  observations=41  events_projected=41`；header_first=True；run_meta ok_with_output。**0 programme-级失败**（本轮 schedule 接口未 1125）。
- **41 有效未来场次**（2026-12-03..2027-07-16）：安德谢夫斯基钢琴/茶花女音乐会版/巴赫大无马拉松/新年音乐会 等
- 真实字段：city=广州(41)、venue=星海音乐厅(40)+二沙岛艺术公园(1, 户外演出 主舞台, 合法非拆分)、program=41/41（programInfo 真实曲目）

### 5. 字段质量与票态
- **split_venue 风险核查通过**: 0 个 星海/音乐厅 拆分；venue=星海音乐厅(40), hall=交响乐演奏大厅(35)/室内乐演奏厅(4)/主舞台(1)/Dynaudio Riverside(1)
- scope=CLASSICAL 26 / MIXED 5 / NON_CLASSICAL 8 / None 2；data_status=VERIFIED 37 / NEEDS_CHECK 4
- **ticket: ON_SALE 39 / UNKNOWN 2**：ON_SALE 仅由源端**验证信号** `allowBuy=Y` 映射，**未从购票链接/文案推断**（任务 §B.5）；2 个 UNKNOWN 为室外/保守项
- price（minPrice/maxPrice→¥100–480 等）、program（programInfo）真实

### 6. M4 消费
`rebuild=PASS、recommendable_rows=26、status_counts={INCLUDED:11, OUTSIDE_WINDOW:15}、on_sale_subset_count=11`（11 个 INCLUDED 且 ON_SALE → 真实可购子集）

### 7. 尚存问题 / 是否阻塞
- XPare 1125 门禁偶发（本轮 0 触发；触及时 `crawl_program` 内部 fallback 空 sessions + schedule_temporary_error→NEEDS_CHECK，正确地不阻塞）
- 室内/户外室外 venue 混入（二沙岛）为合法数据，非拆分
- **不阻塞接入**；READY_FOR_RUNTIME

---

## 交付状态与边界遵守
- **未发布正式交付**、未改 `current_run.json`、未覆盖历史归档
- 仅新增 2 个 runtime 脚本 + 离线 seam 跳过逻辑（在 run 脚本内，不改 Adapter）；未改 Frozen Core / 推荐 / 分类器 / CITY_TZ / 城市归一 / dedup / identity / 广州大剧院已修详情提取 / 不做跨源自动合并
- 未把离线 fixture 结果表述为真实运行结论（真实结论据 --real）

## 结论
两源均 **READY_FOR_RUNTIME**：真实运行成功、获有效未来具体场次、字段/票态诚实、M4 可消费。下一步（非本任务）：owner 授权正式交付时，将两 run 并入多源 Runtime 链并按既有发布流程交付。
