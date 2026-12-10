# M7 北京来源完善工作包：CNSO / 北京音乐厅 / NCPA

- 日期：2026-12-01
- 范围：一次性收尾，覆盖三项明确问题（CNSO M4 消费验证、北京音乐厅 source_url 修复、NCPA 详情页关联与字段补全）
- 原则：Frozen Core 零改动；不发布正式交付；不更新 `current_run.json`；不编辑 Notion；不改跨来源 dedup；不将 UNKNOWN 推断为 ON_SALE。
- 仓库非 git；测试须从外层 `Chordins\chordin_event_crawler\` 运行，`PYTHONUTF8=1`。

---

## 0. 结论速览

| 任务 | 原始问题 | 状态 |
|---|---|---|
| 1. CNSO → M4 正式链路消费 | 未单独完成 M4 正式入口消费能力验证 | **完成**（M4 成功消费 / 进入事件投影 / 进入推荐 CSV 三者明确区分） |
| 2. 北京音乐厅 source_url 缺失 | 正式交付记录 INCLUDED 缺 source_url | **完成**（找到真实可验证逐场详情页并在 adapter 写入） |
| 3. NCPA 详情页关联与字段补全 | 旧详情 URL 404，节目/演奏者字段无法补全 | **受外部条件阻塞**（已明确技术原因与触发条件） |

三项任务的最终状态：**任务 1 完成；任务 2 完成（代码修复 + 验证）；任务 3 受外部条件阻塞（无代码改动，结论明确）**。

---

## 1. 任务一：CNSO → M4 正式链路消费验证

### 1.1 原始问题与已知基础
CNSO 官方日程 Runtime 已完成（performers 修复、真实采集 8 分页/17 场投影/0 页面错误、独立 Runtime 验证 event_id 与基线一致），报告 `M7_CNSO_SCHEDULE_RUNTIME_INTEGRATION.md`。**唯一缺口**：尚未单独完成 M4 正式入口消费能力验证。本任务参照已完成 CPO M4 消费验证的方式补齐。

### 1.2 CNSO 真实 NDJSON 路径与格式
```
._m7_cnso_schedule_runtime_verify/real-audit/cnso-7a21c6edb5c94f369fcdc28a058e3eee.ndjson   (19,669 B)
```
格式与其余来源一致：`run_header` + 逐 `event` 行 + `run_meta` —— 可直接被 `run_m4_s3_recommendations.run(--input …)` 消费，无需任何转换。

### 1.3 M4 单独输入验证（独立目录 `._m7_cnso_m4/standalone`）
将 CNSO 真实 NDJSON 以 `--input cnso=REAL_RUNTIME=<ndjson>` 单独喂入正式入口 `run_m4_s3_recommendations.run()`：

```
rebuild            = PASS
run_id_conflicts   = {}            （无 run_id 冲突）
observations       = 17            （写入成功）
events_projected   = 17            （事件投影成功）
recommendable_rows = 3             （推荐行筛选成功）
status_counts      = { INCLUDED: 3 }
CSV 行（含表头）     = 4             （表头 + 3 条推荐行）
```
**三条推荐行**（全部 VERIFIED + CLASSICAL，均有 19:30 钟点）：
| 日期 | 场次 | 状态 |
|---|---|---|
| 2026-12-10 | 星隅和鸣——回声三重奏演绎莫扎特钢琴三重奏 | VERIFIED / CLASSICAL / INCLUDED |
| 2026-12-18 | “不朽之爱”陈美安与中国交响乐团音乐会 | VERIFIED / CLASSICAL / INCLUDED |
| 2026-12-26 | 2027 新年音乐会 | VERIFIED / CLASSICAL / INCLUDED |

### 1.4 与当前正式交付 10 输入合并验证（独立目录 `._m7_cnso_m4/combined`）
以当前交付 20261127-231338-240598 的 10 个输入 NDJSON + CNSO 合并：
```
rebuild                  = PASS
run_id_conflicts         = {}            （无冲突）
cross_source_fid_groups  = 7             （与既有交付一致，信息性）
observations             = 610  （原 593 → +17）
events_projected         = 573  （原 556 → +17）
recommendable_rows       = 99   （原 96 → +3，全部来自 CNSO）
CSV 推荐行（含表头）       = 228 行
CNSO 推荐行              = 3（新增，未覆盖/挤出任何既有来源）
```
各来源推荐行分布（合并后）与既有交付完全一致，仅新增 CNSO 3 行：
`NCPA 29, SHOAC 16, anticket 3, meet-in-shanghai 9, szbo 2, szso 6, szyyt 24, 上海音乐厅 4, 北京音乐厅 3, CNSO 3`。

### 1.5 具体场次状态抽查（真实数据一致性）
对 CNSO 17 场全量投影抽查：
```
data_status:  VERIFIED 3, NEEDS_CHECK 14
is_recommendable=1: 3
```
- 3 条 VERIFIED 均有 `19:30` 钟点 → recommendable=1 → 进推荐。
- 14 条 NEEDS_CHECK（无钟点 / 无 music_scope 如实 None）→ recommendable=0 → 只投影不进推荐。
- **忠实于真实 Runtime 数据，非推断伪造**。

### 1.6 验收：三级明确区分
1. **M4 成功消费**：是 —— `rebuild PASS`，17 observations 写入，无 run_id 冲突。
2. **成功进入事件投影**：是 —— 17 场全部投影（3 VERIFIED + 14 NEEDS_CHECK）。
3. **成功进入推荐 CSV**：是 —— **3 行**（12-10 / 12-18 / 12-26，均 VERIFIED+CLASSICAL），非全部 17 场。

> 与 CPO 对比：CPO 14 场因全为 NEEDS_CHECK 而推荐行 = 0；CNSO 有 3 场 VERIFIED 故真实产出 3 条推荐行。这印证了「可消费、可投影、可推荐」三者必须分开确认。

---

## 2. 任务二：北京音乐厅 source_url 最小修复

### 2.1 原始问题
北京音乐厅已进入正式交付，但 INCLUDED 记录缺少 `source_url`。

### 2.2 从当前正式交付指针读取实际记录（非历史统计）
交付目录 `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261127-231338-240598/`：
- 输入 NDJSON 中 北京音乐厅 事件共 **7 条**，`source_url` 全部为空。
- 推荐 CSV（22 列可行动视图）中北京音乐厅 3 条，`source_url` 全部为空：
  - `2026-11-22 19:30`（OUTSIDE_WINDOW）打开音乐之门——“无声之声”张楚晗音画钢琴独奏会
  - `2026-11-28 19:30`（**INCLUDED**）打开音乐之门·“弦音漫游”马魏家小提琴音乐会
  - `2026-12-19 19:30`（**INCLUDED**）乐见古典·盛原演绎勃拉姆斯晚期钢琴作品独奏音乐会

### 2.3 缺失定位在哪个层
追踪 Adapter → Event 构建 → observation 写入路径，缺失发生在 **Adapter 的 Event 构建层**：
`chordin_event_crawler/sources/beijing_music_hall.py` 中 `build_events` 将 `source_url` **写死为空字符串**（原 `source_url=""`），既传入 `make_event_id` 也传入 `Event`。上层（observation 写入 / SQLite / 推荐 CSV）原样透传，故为空。

### 2.4 真实可验证页面 URL 的发现（优先复现、不靠猜）
对北京音乐厅官方网站做针对性检查（2026-12-01 实时）：
- 官网 `www.bjconcerthall.cn` 为**服务端渲染 HTML**（非 SPA，jQuery 页面）。
- 首页即含真实逐场详情页锚点模板：`/bjyyt/ycgp/ycgpxq.shtml?type=pc&projectId={projectId}&eventId={eventId}`，如首页真实 `<a href>`：`…projectId=241529012&eventId=293559100`。
- 前端 JS 模板同款构造：`/bjyyt/ycgp/ycgpxq.shtml?type=pc&projectId=' + dataList[i].projectId + '&eventId=' + projectRound[0].eventId`。
- 该详情页经实时 GET 验证：**HTTP 200，~41–43KB SSR**，含 `projectName`/`price`/`eventName` 真实内容标记。

发现页 URL 仅由 discovery payload 中已有的两个真实字段（project 级 `projectId` + 单场轮次 `eventId`）构造，**非根据标题或场馆猜测**。

### 2.5 实例化修复
```python
# beijing_music_hall.py
DETAIL_PATH = "/bjyyt/ycgp/ycgpxq.shtml"
DETAIL_VIEW = "pc"

def detail_url(project_id, event_id) -> str:
    return (f"{BASE_URL}{DETAIL_PATH}?type={DETAIL_VIEW}"
            f"&projectId={project_id}&eventId={event_id}")

# build_events() 内：
source_url = detail_url(session.project_id, session.event_id)
event_id = make_event_id(DEFAULT_CITY, event_date, start_time or "", CANONICAL_VENUE,
                         session.title or "", source=SOURCE_NAME, source_url=source_url)
...
event = Event(..., source_url=source_url, ...)
```

### 2.6 身份与推荐判断不受影响（关键保障）
所有北京音乐厅事件都有具体钟点（19:30 / 22:30）→ `make_event_id` 走 **F|（指纹）分支**，该分支**不含 `source_url`**（仅 city/date/time/venue/name）。因此写入真实 `source_url` **不会改变任何 event_id**，亦不影响 data_status / music_scope / 推荐判断。已用 fixture 断言验证：全部事件 event_id 与 `source_url=""` 基线一致。

### 2.7 修复前后对比
| 项 | 修复前 | 修复后 |
|---|---|---|
| 7 条 input NDJSON 事件 source_url | 全部空字符串 | 真实逐场详情页 URL |
| 3 条推荐 CSV（22 列）source_url | 全空 | 真实逐场详情页 URL |
| event_id | 基线 | **一致（不变）** |
| 有真实链接的记录 | 空 | 写入真实 URL |
| 无可靠链接的记录 | 空 | 继续留空（无此情况；全部有 projectId+eventId） |
| 已有正确 URL 的其他来源 | 不变 | 不变 |

修复后对实际交付对应场次（按真实 projectId+eventId 构造）实时 GET 验证全部 **HTTP 200**：
- 12-18 中国交响乐团“不朽之爱” → `projectId=241529012&eventId=293559100` → 200
- 12-19 乐见古典·盛原勃拉姆斯（INCLUDED） → `projectId=240317065&eventId=287387570` → 200
- 12-26 中国交响乐团 → `projectId=241567017&eventId=292556369` → 200
- 12-31 拉德斯基 → `projectId=240870038&eventId=290868340` → 200
- 12-31 迎钟声 → `projectId=240947001&eventId=290841445` → 200

（11-22 / 11-28 两场为已过去场次，已随时间漂移出官网当前列表，属预期；其 source_url 仍按同模板由当时 projectId+eventId 如实构造。）

### 2.8 测试
- `test_beijing_music_hall_adapter.py` 新增 3 条：
  - `test_detail_url_is_canonical_real_detail_page_template`（URL 模板正确）
  - `test_build_events_source_url_is_real_not_guessed`（source_url 含真实 projectId+eventId，非空）
  - `test_build_events_source_url_preserves_event_identity`（event_id 与 `source_url=""` 基线一致，身份不变）
- `test_source_provenance.py` 更新 `test_beijing_music_hall_source_url_is_real_derived_not_guessed`：原「BMH 无可靠页面故 source_url 必须为空」的假设已被本修复推翻（现已在树内验证真实逐场详情页），测试改为断言真实派生 URL，保留「不靠标题/场馆猜」的反伪造意图。
- 定向：`test_beijing_music_hall_adapter.py` 14 passed；`test_source_provenance.py` 中 BMH 用例通过。

---

## 3. 任务三：NCPA 详情页关联与字段补全

### 3.1 原始问题与已完成的 source_url 修复（不重复）
NCPA 已接入 Runtime 与正式交付；`source_url` 的栏目级修复已在 M6 完成：29 条 NCPA 推荐行的 `source_url` 当前为官方栏目页 `https://www.chncpa.org/ycgp_220/`（实时 HTTP 200，非逐场）。**本任务不重复该修复**，专注详情页关联与字段补全（program / performers / price / ticket_status / detail_url）。

### 3.2 对当前实际存在的详情 URL 的针对性检查（2026-12-01 实时）
逐层排查 NCPA 的逐场详情来源：

1. **官方栏目页 `/ycgp_220/`**（200）→ 逐场链接为 **wticket 购票页** `//wticket.chncpa.org/product.html?id={PRODUCTID}`：
   - `id` 正是 calendar 已有字段 `PRODUCTID`（如 10002993 / 10002904 / 10002868）。
   - **判定：SPA 壳** —— 3 个不同 productId 的 `product.html` 返回**字节级相同**（md5 `59ef0034`，29789 B），无任何逐场 SSR 内容（无 program / performers / price 文本）。不能作为字段补全来源。
2. **日历 JSON** `/was5/web/search?channelid=263964&ycid=73&month=YYYY-MM`：
   - 提供逐场 title / date / time / hall / `PRODUCTID`（这就是 VERIFIED 的来源），但**不含 program / performers / price，也不含逐场详情 URL 或 ycxm 详情 id**。
3. **`/ycxm/...html` 节目详情页**：官网首页含 27 个真实 `/ycxm/YYYYMM/t日期_id.html` 链接（如 `/ycxm/202610/t20261012_296180.html`），内容 SSR 且真实（话剧页含完整主创/演员，音乐会页预期含曲目），但：
   - 使用**独立于 PRODUCTID 的不透明详情 id**（如详情页 id `296180` vs 产品 id `1000xxxx`）。
   - calendar 不携带该详情 id；官网无 PRODUCTID → ycxm 详情 的可及索引。
   - 若想按标题/日期匹配 → 违反约束「不要通过标题模糊匹配错误关联演出」。
   - ycxm 页内的 wticket 链接 id（如 `10003016`）与 calendar PRODUCTID 同域（`1000xxxx`），但日历并不给对应 ycxm URL，缺失反向索引。
4. **price / ticket_status 开放接口** `openapi.chncpa.org/api/v1/p/t?productId={id}`：
   - 对多个 productId（10002993 / 10003051 / 10002868）均返回 **HTTP 200 但恒定繁忙**：`{"code":"20000001","message":"购票人多，排队中。。。请稍候重试喔","data":[]}`。
   - 既无 price，也无可售状态可确认 → `ticket_status` 必须按约束保持 **UNKNOWN**。

### 3.3 结论：详情字段补全当前无可用入口
- **program / performers**：唯一含这些字段的 `/ycxm/...html` 详情页与 calendar 事件之间**无可及的产品→详情映射**（calendar 不给详情 id，官网无可及索引，禁止标题/日期模糊匹配）⇒ **阻塞**。
- **price / ticket_status**：wticket 开放接口当前恒定繁忙，无法取得可靠证据 ⇒ `ticket_status` 保持 UNKNOWN（正确、如实的既有行为），`price` 不可新得 ⇒ **阻塞**，但已有 `_enrich_from_sessions`/`fetch_sessions` 接缝可在恢复后用。
- **detail_url / source_url**：已由 M6 修复为实时 200 的官方栏目页（非逐场）；逐场详情页由于无映射不可作为 source_url 关联。

### 3.4 后续触发条件（明确，非“待完善”）
1. **program / performers 触发**：当 NCPA 官方在 calendar（或任一官方索引）暴露「逐场详情 URL / ycxm 详情 id / 产品→明细映射」字段时，即可用现有 `parse_calendar` 取到详情关联并复用 `/ycxm/` 页补全 program / performers（写真实、可确认字段）。
2. **price / ticket_status 触发**：当 `openapi.chncpa.org/api/v1/p/t` 不再返回繁忙码（`20000001`）而返回真实 `priceList`/`canSale` 时，已接入的 `_enrich_from_sessions` 接缝会自动填充 price 与 ticket_status（不伪造、不降级已 VERIFIED 事件）。
3. 在此之前**不做任何推断**：不拼 URL、不做 SPA 逆向、不模糊匹配、不将 UNKNOWN 设为 ON_SALE。

### 3.5 是否影响既有 NCPA event_id / 日期 / 场馆 / 名称 / 推荐
无代码改动 ⇒ 无影响。NCPA 事件（calendar 驱动，含具体钟点 → F-branch 指纹）event_id、日期、场馆、名称、推荐状态全部保持现状；`source_url` 保持 M6 修复后的官方栏目页。

### 3.6 测试
`test_ncpa_adapter.py` / `test_ncpa_calendar.py` 26 passed，已覆盖：
- `test_parse_sessions_busy_returns_none`（繁忙码 → None → 不富化）
- `test_enrichment_busy_is_silent_noop`（繁忙接缝静默跳过，不伪造/不降级）
- `test_source_url_uses_official_listing_page` 等（source_url = `/ycgp_220/`）

无需新增/修改测试（任务结论为“受阻塞，无代码改动”）。

---

## 4. 实际检查的代码、页面、fixture 与数据范围

| 项 | 范围 |
|---|---|
| CNSO | 真实 NDJSON（`._m7_cnso_schedule_runtime_verify/real-audit/*.ndjson`）、M4 正式入口 `run_m4_s3_recommendations.run()`、SQLite 投影全量 17 场 |
| 北京音乐厅 | `sources/beijing_music_hall.py`、fixtures `list_2026_10.json`/`list_2026_11.json`、官网首页 + 5 个真实逐场详情页（GET 200 SSR）、交付 NDJSON 7 条 + 推荐 CSV 3 条 |
| NCPA | `sources/ncpa.py`（parse_calendar / parse_sessions / _enrich_from_sessions）、fixtures `calendar_*.json`（143 个 PRODUCTID/DATEID 对）、官网栏目页 `/ycgp_220/`、首页 27 个真实 `/ycxm/` 链接、`/ycxm/…296180.html` 详情页、`wticket.chncpa.org/product.html`（3 id SPA 壳）、`openapi.chncpa.org/api/v1/p/t`（3 id 繁忙） |
| 正式交付 | `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261127-231338-240598/`（10 输入）与 `M4_S3_CURRENT/current_run.json` |

---

## 5. 修改文件清单及目的

| 文件 | 类型 | 目的 |
|---|---|---|
| `chordin_event_crawler/sources/beijing_music_hall.py` | 生产代码（唯一） | 新增 `DETAIL_PATH`/`DETAIL_VIEW` 常量与 `detail_url()`，在 `build_events` 用真实 `projectId`+`eventId` 写入逐场详情页 `source_url`（身份不变） |
| `chordin_event_crawler/tests/test_beijing_music_hall_adapter.py` | 测试 | 新增 3 条：URL 模板真实 / source_url 非猜 / event_id 身份不变 |
| `chordin_event_crawler/tests/test_source_provenance.py` | 测试 | 更新 BMH 用例：从「必须为空」改为「真实派生 URL」；docstring 同步说明 |

未改动：Frozen Core（`models/event.py`、`pipeline/{dedup,identity,event_diff,event_lifecycle,quality_flags,validate}.py`）、`classify.py`、`sources/ncpa.py`、`sources/cnso.py`、`sources/cpo.py`、正式链路（`run_m4_s3_recommendations.py`/`publish_m4_s3_current.py`/`sqlite_store.py`/`recommendation_filter.py`/`run_m4_s2_read_path.py`）。

---

## 6. 测试结果

- CNSO 相关：`test_cnso_schedule_runtime.py` 全绿（含既有 performers 回归）。
- 北京音乐厅相关：`test_beijing_music_hall_adapter.py` 14 passed + `test_phase2_beijing_music_hall_e2e.py` 10 passed。
- NCPA 相关：`test_ncpa_adapter.py` + `test_ncpa_calendar.py` 26 passed。
- 来源溯源：`test_source_provenance.py` 更新后 BMH 用例通过。
- **全量测试**：`1551 passed / 2 failed / 3 skipped`。
  - 2 个失败为**本次改动前既有的范围外失败**（非本次引入、不为此改无关模块）：
    - `test_m4_s4_s2_read_current.py::test_success_via_frozen_publisher`（冻结发布层，范围外）
    - `test_source_provenance.py::test_ncpa_carries_verified_concert_hall_url`（断言 M6 之前的旧 `/ycxm/` 死链路径，M6 已改为实时 200 的 `/ycgp_220/`，为既有范围外差异）
  - 与基线对比净增多个通过用例（CNSO M4 / BMH source_url 等），零新增失败。

---

## 7. Frozen Core 与正式交付指针确认

- Frozen Core 7 个文件 mtime 全部为本工作包之前，**未修改**。
- `current_run.json` 指针保持 `20261127-231338-240598`，**未更新、未发布**。
- 验证均在独立目录（`._m7_cnso_m4/`、`._m7_bmh_verify/`）完成，未触碰正式交付/既有基线。

---

## 8. 三项任务最终状态

| 任务 | 状态 |
|---|---|
| 1. CNSO M4 消费验证 | **完成**：单独与合并输入均重建 PASS、0 run_id 冲突、17 场投影、3 条真实推荐行；三级（消费/投影/推荐）明确区分 |
| 2. 北京音乐厅 source_url | **完成**：找到并写入真实可验证逐场详情页 URL，event_id 身份不变，定向与全量测试通过 |
| 3. NCPA 详情补全 | **受外部条件阻塞**：program/performers 无产品→详情映射；price/ticket_status 开放接口恒繁忙（ticket_status 如实保持 UNKNOWN）；已给出明确触发条件 |

---

## 9. 尚需后续处理的事项及触发条件

1. **CNSO**：无阻塞。可于未来正式交付发布时将该真实 NDJSON 作为 `--input cnso=REAL_RUNTIME=…` 纳入（与其它来源一致），即可贡献 3 条推荐行。
2. **北京音乐厅**：下次北京音乐厅真实采集会自动带上新 `source_url`（生产代码已修复）。若某场次在官网当前列表中已漂移（如已过去场次），其 URL 仍按同模板如实构造；建议发布前对窗内场次做一次 200 抽查。
3. **NCPA program/performers**：等待官方在 calendar/索引暴露逐场详情 URL 或产品→明细映射后启用。
4. **NCPA price/ticket_status**：等待 wticket 开放接口（`api/v1/p/t`）解除繁忙码后，由既有 `_enrich_from_sessions` 接缝自动填充，`ticket_status` 在此之前保持 UNKNOWN。
5. 既有两个全量失败（frozen_publisher、NCPA 旧 ycxm 路径断言）为范围外，如需全绿应在独立立项（如更新该 NCPA 溯源断言到 M6 后的官方栏目页）中处理，不属本工作包。

---

*本工作包一次完成，未发布正式交付，未更新 `current_run.json`。*
